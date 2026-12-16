"""Recover a run after a step failed (issue #110, SDD-02 §8.3).

- `tsl state retry`: a step whose attempt never finished (the session died, a network or tool
  failure) runs again in the same run, as a new attempt on exactly the same inputs.
- `tsl state rewind`: go back to an earlier step with a recorded note. That step runs again with
  the note as feedback (hashed like a gate comment), and every step after it runs again too.

Neither command changes a step's inputs: a step's inputs stay the hashed outputs of the steps
before it. Each use counts against the step's `rework` budget (max_rework) and is recorded in
state.json `recoveries`. A step that decide judged (RETRY, ESCALATE) keeps its own path: the
retry budgets, and the escalation gate's approve / changes / reject. In the product repos nothing
is ever lost: uncommitted edits of a replaced attempt are stashed, and commits a rewind takes off
the run branch stay under refs/tsl/replaced/<run>/<step>-a<n>."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tsl.approvals import approvals_md
from tsl.core.clock import iso
from tsl.core.errors import TslError
from tsl.core.jsonio import read_json, write_json
from tsl.core.paths import approvals_path, feedback_path, sibling
from tsl.core.repo import Companion
from tsl.core.runtime import Runtime
from tsl.gitops.git import Git, GitError
from tsl.orchestrator import workflow as wfmod
from tsl.orchestrator.run import RunCtx
from tsl.state.session import bind, compile_policy
from tsl.state.store import close_step, latest, open_steps


def run_work_pathspec() -> list[str]:
    """Pathspec of a product clone's work, without the engineer's local secret files (.env,
    keys: session.SENSITIVE_READ): a stash or a cleanliness check never takes those away."""
    from tsl.state.session import SENSITIVE_READ

    return ["--", ".", *(f":(exclude,glob)**/{p}" for p in SENSITIVE_READ)]


REASON_MAX = 500
NOTE_MAX = 2000
COMMITTED = ("DONE", "ACCEPTED")  # a code step in these left a checkpoint commit (SDD-02 §10.3)


def rework_feedback(
    comp: Companion,
    run_id: str,
    step: str,
    n: int,
    comment: str | None,
    comment_sha256: str,
    keep: bool = False,
) -> None:
    """feedback.v1 for attempt n of `step` with a rework comment, read by attempt n+1. A gate's
    changes comment replaces what decide wrote for that attempt (the approver may overrule its
    findings). With `keep` (a rewind's note), decide's gate failures and findings stay and the
    note is added."""
    p = comp.path(feedback_path(run_id, step, n))
    fb: dict[str, Any] = dict(read_json(p)) if keep and p.is_file() else {}
    fb.setdefault("schema", "feedback.v1")
    fb.setdefault("kind", "rework")
    for key in ("gate_failures", "findings", "dropped", "must_resolve"):
        fb.setdefault(key, [])
    fb.update(
        {
            "run_id": run_id,
            "step": step,
            "from_attempt": n,
            "comment_sha256": comment_sha256,
            "comment": comment,
        }
    )
    write_json(p, fb)


def _text(value: str, name: str, limit: int, cmd: str) -> str:
    text = " ".join((value or "").split())
    if not text:
        raise TslError("E-USE-01", detail=f"--{name} must say why (one line is enough)", cmd=cmd)
    if len(text) > limit:
        raise TslError("E-USE-01", detail=f"--{name} is longer than {limit} characters", cmd=cmd)
    return text


def _open_run(
    rt: Runtime, comp: Companion, run_id: str, cmd: str, take_over: bool
) -> tuple[RunCtx, dict[str, Any]]:
    """The run, checked as resume checks it: open, lock held, the caller owns it, the tsl major
    it was pinned to, and no other live session holds it (unless --take-over). Returns the
    owner's identity."""
    from tsl.state.service import _major, _owner_check, _pull

    _pull(comp)
    ctx = RunCtx(rt, comp, run_id)
    _not_completed(ctx, cmd)
    ctx.assert_lock_held()
    me = _owner_check(rt, ctx)
    if _major(ctx.state["pinned"]["tsl"]) != _major(rt.tsl_version):
        raise TslError("E-VER-01", a=rt.tsl_version, what="run pin", b=ctx.state["pinned"]["tsl"])
    if not take_over:
        ctx.assert_session()
    return ctx, me


def _not_completed(ctx: RunCtx, cmd: str) -> None:
    if ctx.state["status"] == "COMPLETED":
        raise TslError(
            "E-RUN-05",
            status=f"COMPLETED ({ctx.state.get('end_reason')})",
            command=cmd,
            needed="an open run",
            hint="start a new run: the lock is already released",
        )


def _skill_step(ctx: RunCtx, sid: str, cmd: str) -> dict[str, Any]:
    st: dict[str, Any] | None = next((s for s in ctx.state["steps"] if s["id"] == sid), None)
    if st is None or st.get("kind") != "skill":
        skills = [s["id"] for s in ctx.state["steps"] if s.get("kind") == "skill"]
        raise TslError(
            "E-USE-01",
            detail=f"{sid} is not a skill step of this run ({', '.join(skills)})",
            cmd=cmd,
        )
    return st


def _rework_left(ctx: RunCtx, st: dict[str, Any], cmd: str) -> None:
    if int((st.get("budget_used") or {}).get("rework", 0)) >= ctx.max_rework:
        raise TslError(
            "E-RUN-05",
            status=f"rework limit reached on {st['id']} ({ctx.max_rework})",
            command=cmd,
            needed="rework left on the step",
            hint=f"start a new run: tsl state cancel {ctx.run_id} --reason ... frees the lock",
        )


def _session_now(rt: Runtime, st: dict[str, Any]) -> None:
    """This session holds the run from now on, as resume records it: after --take-over the next
    tsl call from this session is not refused as another session's (E-RUN-11)."""
    session = rt.session_id()
    if session:
        st["active_session"] = {
            "session_id": session,
            "since": iso(rt.clock()),
            "host_hash": (st.get("active_session") or {}).get("host_hash", "h_0000"),
        }


def _rebind(rt: Runtime, comp: Companion, ctx: RunCtx) -> None:
    """Bind this session to the run as resume does, so its hooks apply the run's policy."""
    from tsl.state import lock as lockmod

    session = rt.session_id()
    if session and ctx.state["status"] == "RUNNING":
        bind(
            rt,
            comp,
            session,
            ctx.run_id,
            lockmod.lock_rel(ctx.state),
            compile_policy(rt, comp, ctx.run_id, ctx.state["pinned"]["tsl"]),
        )


def _clone(ctx: RunCtx, repo: str) -> Path | None:
    c = ctx.comp.product_clone(repo)
    return Path(c) if c is not None else None


def _on_run_branch(ctx: RunCtx, cmd: str) -> None:
    """tsl changes git only on its own run's branch; everything else in a clone is the
    developer's (#110). Before a stash or a reset, each product clone of the run must have the
    run's branch checked out; E-RUN-05 otherwise, naming the repo and how to switch back."""
    for repo, b in sorted((ctx.state.get("branch") or {}).items()):
        clone = _clone(ctx, repo)
        if clone is None:
            continue
        here = Git(clone).run("symbolic-ref", "-q", "--short", "HEAD", check=False).stdout.strip()
        name = str(b["name"])
        if here != name:
            raise TslError(
                "E-RUN-05",
                status=f"{repo} is on {here or 'a detached HEAD'}",
                command=cmd,
                needed=f"{repo} on the run's branch {name}",
                hint=f"git -C {clone} switch {name}, then repeat",
            )


def _set_aside(ctx: RunCtx, label: str, done: list[str] | None = None) -> list[str]:
    """Stash the uncommitted edits in each product repo of the run (git stash -u), so a replaced
    attempt's half-done changes are not built on and are not lost. Returns the repos stashed;
    `done` collects what was changed, for the error when a later repo fails."""
    out: list[str] = []
    for repo in sorted(ctx.state.get("branch") or {}):
        clone = _clone(ctx, repo)
        if clone is None:
            continue
        g = Git(clone)
        try:
            if g.out("status", "--porcelain", *run_work_pathspec()):
                msg = f"tsl {ctx.run_id}: {label}"
                g.run("stash", "push", "-q", "-u", "-m", msg, *run_work_pathspec())
                out.append(repo)
                if done is not None:
                    done.append(f"{repo} stashed (git stash list: tsl {ctx.run_id}: {label})")
        except GitError as exc:
            raise exc.tsl() from None
    return out


def _start_points(ctx: RunCtx, order: list[str], committed: list[str]) -> dict[str, str]:
    """Per product repo, the commit the earliest of `committed` code steps started from (its last
    attempt's checks.json product_changes base_sha). E-RUN-05 when it is not recorded."""
    out: dict[str, str] = {}
    for sid in [s for s in order if s in committed]:
        a = latest(ctx.step(sid)) or {}
        rel = str(a.get("artifact") or "")
        p = ctx.comp.path(sibling(rel, ".checks.json")) if rel else None
        if p is None or not p.is_file():
            raise TslError(
                "E-RUN-05",
                status=f"{sid}'s checks record is missing",
                command="state rewind",
                needed="the commit the code step started from",
                hint="start a new run",
            )
        for ch in read_json(p).get("product_changes") or []:
            out.setdefault(str(ch["repo"]), str(ch["base_sha"]))
    return out


def _move_back(
    ctx: RunCtx, starts: dict[str, str], label: str, done: list[str] | None = None
) -> list[dict[str, str]]:
    """Move each run branch back to where the earliest rewound code step started. Its commits
    stay under refs/tsl/replaced/<run>/<label>; uncommitted edits were stashed before."""
    out: list[dict[str, str]] = []
    for repo, base in sorted(starts.items()):
        clone = _clone(ctx, repo)
        if clone is None:
            continue
        g = Git(clone)
        try:
            head = g.head()
            if head == base:
                continue
            ref = f"refs/tsl/replaced/{ctx.run_id}/{label}"
            g.run("update-ref", ref, head)
            g.run("reset", "-q", "--hard", base)
        except GitError as exc:
            raise exc.tsl() from None
        out.append({"repo": repo, "moved_to": base, "kept_at": ref})
        if done is not None:
            done.append(f"{repo} moved back to {base[:12]} (old commits at {ref})")
    return out


def _later_commits(
    ctx: RunCtx, order: list[str], affected: set[str], starts: dict[str, str]
) -> list[str]:
    """Committed code steps outside the rewind whose change sits after a branch's reset point:
    moving the branch back would take their commits off it while they stay DONE."""
    out: list[str] = []
    for sid in order:
        if sid in affected or ctx.kinds().get(sid) != "skill" or not ctx.skill_for(sid).is_code:
            continue
        st = ctx.step(sid)
        if st["status"] not in COMMITTED or not st.get("attempts"):
            continue
        rel = str((latest(st) or {}).get("artifact") or "")
        p = ctx.comp.path(sibling(rel, ".checks.json")) if rel else None
        changes = read_json(p).get("product_changes") or [] if p is not None and p.is_file() else []
        for ch in changes:
            base = starts.get(str(ch["repo"]))
            clone = _clone(ctx, str(ch["repo"])) if base else None
            if clone is None or base is None:
                continue
            started = str(ch["base_sha"])
            after = Git(clone).ok("merge-base", "--is-ancestor", base, started)
            if after:
                out.append(sid)
                break
    return out


def retry(
    rt: Runtime, comp: Companion, run_id: str, step: str, reason: str, take_over: bool = False
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Run a step again as a new attempt on the same inputs: its attempt never finished."""
    cmd = "state retry"
    why = _text(reason, "reason", REASON_MAX, cmd)
    warnings: list[dict[str, str]] = []
    ctx, me = _open_run(rt, comp, run_id, cmd, take_over)
    with ctx.store.local_lock():
        ctx.state = ctx.store.load()
        _not_completed(ctx, cmd)
        st = _skill_step(ctx, step, cmd)
        a = latest(st)
        decided = a is not None and (a.get("outcome") or a.get("decided_at"))
        if st["status"] != "IN_PROGRESS" or a is None or decided:
            hint = {
                "WAITING_APPROVAL": f"the step escalated: sign its gate (tsl gate {run_id}) or "
                f"go back with tsl state rewind {run_id} --to <step> --note ...",
                "DONE": f"it passed: go back with tsl state rewind {run_id} --to {step} --note ...",
                "ACCEPTED": f"it was accepted: tsl state rewind {run_id} --to {step} --note ...",
                "WAITING_INPUT": "answer its questions, then tsl state resume",
            }.get(str(st["status"]), f"tsl next {run_id}")
            raise TslError(
                "E-RUN-05",
                status=f"{step} is {st['status']}"
                + (f", attempt {a['n']} decided {a.get('outcome')}" if decided and a else ""),
                command=cmd,
                needed="a step whose attempt never finished",
                hint=hint,
            )
        if ctx.state["status"] != "RUNNING":
            raise TslError(
                "E-RUN-05",
                status=ctx.state["status"],
                command=cmd,
                needed="a running run",
                hint=f"tsl state resume {run_id}",
            )
        _rework_left(ctx, st, cmd)
        n = int(a["n"])
        if ctx.skill_for(step).is_code:
            _on_run_branch(ctx, cmd)  # before any stash: never another branch's work
        stashed = _set_aside(ctx, f"{step} a{n}") if ctx.skill_for(step).is_code else []
        entry = {
            "kind": "retry",
            "step": step,
            "attempt": n,
            "reason": why,
            "by": str(me.get("pseudonym") or "?"),
            "at": iso(rt.clock()),
        }

        def apply(s: dict[str, Any]) -> None:
            t = next(x for x in s["steps"] if x["id"] == step)
            t["status"] = "READY"
            t["budget_used"]["rework"] += 1
            close_step(s, step)
            _session_now(rt, s)
            s.setdefault("recoveries", []).append(entry)

        ctx.state = ctx.store.update(apply)
        ctx.emit("step.invalidated", {"step": step, "cause_step": step, "reason": "manual_retry"})
        _rebind(rt, comp, ctx)
        ctx.push_best_effort(f"tsl({run_id}): retry {step} a{n}", warnings)
    return {
        "run_id": run_id,
        "step": step,
        "replaced_attempt": n,
        "next_attempt": n + 1,
        "stashed": stashed,
        "rework_used": int(ctx.step(step)["budget_used"]["rework"]),
        "rework_max": ctx.max_rework,
    }, warnings


def rewind(
    rt: Runtime, comp: Companion, run_id: str, to: str, note: str, take_over: bool = False
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Go back to step `to` with a recorded note: it and every step after it run again."""
    cmd = "state rewind"
    text = _text(note, "note", NOTE_MAX, cmd)
    warnings: list[dict[str, str]] = []
    ctx, me = _open_run(rt, comp, run_id, cmd, take_over)
    with ctx.store.local_lock():
        ctx.state = ctx.store.load()
        _not_completed(ctx, cmd)
        st = _skill_step(ctx, to, cmd)
        last = latest(st)
        if last is None:
            raise TslError(
                "E-RUN-05",
                status=f"{to} has not run yet",
                command=cmd,
                needed="a step that has run",
                hint=f"tsl next {run_id}",
            )
        status = ctx.state["status"]
        waiting = [g for g in ctx.state.get("gates", []) if g["status"] == "WAITING_APPROVAL"]
        if status == "PAUSED_INPUT":
            raise TslError(
                "E-RUN-05",
                status=status,
                command=cmd,
                needed="a run not waiting for answers",
                hint=f"answer the questions, then tsl state resume {run_id}",
            )
        if status == "PAUSED_APPROVAL" and any(g["kind"] != "escalate" for g in waiting):
            raise TslError(
                "E-RUN-05",
                status=status,
                command=cmd,
                needed="no workflow gate waiting",
                hint="the approver chooses changes or reject on the gate (tsl gate)",
            )
        later = wfmod.downstream(ctx.snapshot, to)
        affected = {to, *later}
        if any(
            s["id"] in affected and s.get("kind") == "pr" and s["status"] == "DONE"
            for s in ctx.state["steps"]
        ):
            raise TslError(
                "E-RUN-05",
                status="pull request opened",
                command=cmd,
                needed="a run before its pull request",
                hint="start a new run",
            )
        withdrawn = [
            str(g["id"]) for g in waiting if g["kind"] == "escalate" and g.get("step") in affected
        ]
        signed = approvals_md.load(comp.path(approvals_path(run_id))) if withdrawn else {}
        for gid in withdrawn:
            e = approvals_md.entry(signed, gid)
            if e is not None and e.get("signature"):
                # An approver already decided it; resume applies that decision, never a rewind.
                raise TslError(
                    "E-RUN-05",
                    status=f"{gid} is signed",
                    command=cmd,
                    needed="an escalation gate nobody has signed",
                    hint=f"tsl state resume {run_id} applies the signed decision",
                )
        _rework_left(ctx, st, cmd)
        n = int(last["n"])
        order = [str(s["id"]) for s in ctx.state["steps"]]
        code = [
            s
            for s in order
            if s in affected and ctx.kinds().get(s) == "skill" and ctx.skill_for(s).is_code
        ]
        committed = [
            s for s in code if ctx.step(s)["status"] in COMMITTED and ctx.step(s)["attempts"]
        ]
        starts = _start_points(ctx, order, committed) if committed else {}
        if starts and (others := _later_commits(ctx, order, affected, starts)):
            raise TslError(
                "E-RUN-05",
                status=f"{', '.join(others)} committed code after {to}'s start point",
                command=cmd,
                needed="no committed code step outside the rewind after it",
                hint="rewind to the earliest of those steps instead, or start a new run",
            )
        if code:
            _on_run_branch(ctx, cmd)  # before any stash or reset: never another branch
        label = f"{to}-a{n}"
        done: list[str] = []
        try:
            stashed = _set_aside(ctx, f"rewind to {to}", done) if code else []
            moved = _move_back(ctx, starts, label, done) if starts else []
        except TslError as exc:
            if not done:
                raise
            raise TslError(
                "E-GIT-01",
                op="rewind",
                detail=f"{exc.message[:100]}; already done: {'; '.join(done)}; run state unchanged",
                next="fix that, then repeat the rewind (stashes and refs/tsl/replaced keep the "
                "work)",
            ) from None
        sha = approvals_md.comment_sha256(text)
        # The note is the only new input: feedback on the last attempt, as a gate's changes
        # comment is, kept with what decide wrote there.
        rework_feedback(comp, run_id, to, n, text, sha, keep=True)
        reran = [s["id"] for s in ctx.state["steps"] if s["id"] in later and s.get("attempts")]
        entry = {
            "kind": "rewind",
            "step": to,
            "attempt": n,
            "note_sha256": sha,
            "invalidated": reran,
            "by": str(me.get("pseudonym") or "?"),
            "at": iso(rt.clock()),
        }
        now = iso(rt.clock())

        def apply(s: dict[str, Any]) -> None:
            for x in s["steps"]:
                if x["id"] == to:
                    x["status"] = "READY"
                    bu = x["budget_used"]
                    if bu["rework"] == 0:  # fresh retries for the reworked step, as on changes
                        bu["checks"] = bu["review"] = bu["verifier"] = 0
                    bu["rework"] += 1
                elif x["id"] in later:
                    if x.get("kind") == "skill":
                        x["status"] = "STALE" if x.get("attempts") else "PENDING"
                    else:
                        x["status"] = "PENDING"
            for g in s.get("gates", []):
                if g["id"] in withdrawn and g["status"] == "WAITING_APPROVAL":
                    g["status"], g["decided_at"] = "WITHDRAWN", now
            for c in open_steps(s):
                if c.get("step") in affected:
                    close_step(s, str(c["step"]))
            for repo, base in starts.items():
                if repo in s.get("branch", {}):
                    s["branch"][repo]["head_sha"] = base
            # Another escalation still waiting (a step the rewind does not touch) keeps the run
            # paused for its approver.
            still = any(g["status"] == "WAITING_APPROVAL" for g in s.get("gates", []))
            s["status"] = "PAUSED_APPROVAL" if still else "RUNNING"
            _session_now(rt, s)
            s.setdefault("recoveries", []).append(entry)

        ctx.state = ctx.store.update(apply)
        for sid in [to, *reran]:
            ctx.emit("step.invalidated", {"step": sid, "cause_step": to, "reason": "rewind"})
        if ctx.state["status"] != status:
            ctx.emit(
                "run.status_changed",
                {"from": status, "to": ctx.state["status"], "reason_code": "resumed"},
            )
        _rebind(rt, comp, ctx)
        ctx.push_best_effort(f"tsl({run_id}): rewind to {to}", warnings)
    return {
        "run_id": run_id,
        "step": to,
        "from_attempt": n,
        "note_sha256": sha,
        "rerun": reran,
        "withdrawn_gates": withdrawn,
        "status": ctx.state["status"],
        "stashed": stashed,
        "branches_moved": moved,
        "rework_used": int(ctx.step(to)["budget_used"]["rework"]),
        "rework_max": ctx.max_rework,
    }, warnings
