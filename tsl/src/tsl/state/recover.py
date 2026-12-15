"""Recover a run after a step failed (issue #110, SDD-02 §8.3).

- `tsl state retry`: a step whose attempt never finished (the session died, a network or tool
  failure) runs again in the same run, as a new attempt on exactly the same inputs.
- `tsl state rewind`: go back to an earlier step with a recorded note. That step runs again with
  the note as feedback (hashed like a gate comment), and every step after it runs again too.

Neither command changes a step's inputs: a step's inputs stay the hashed outputs of the steps
before it. Each use counts against the step's `rework` budget (max_rework) and is recorded in
state.json `recoveries`. A step that decide judged (RETRY, ESCALATE) keeps its own path: the
retry budgets, and the escalation gate's approve / changes / reject."""

from __future__ import annotations

from typing import Any

from tsl.approvals import approvals_md
from tsl.core.clock import iso
from tsl.core.errors import TslError
from tsl.core.jsonio import write_json
from tsl.core.paths import feedback_path
from tsl.core.repo import Companion
from tsl.core.runtime import Runtime
from tsl.orchestrator import workflow as wfmod
from tsl.orchestrator.run import RunCtx
from tsl.state.session import bind, compile_policy
from tsl.state.store import close_step, latest, open_steps

REASON_MAX = 500
NOTE_MAX = 2000


def _text(value: str, name: str, limit: int, cmd: str) -> str:
    text = " ".join((value or "").split())
    if not text:
        raise TslError("E-USE-01", detail=f"--{name} must say why (one line is enough)", cmd=cmd)
    if len(text) > limit:
        raise TslError("E-USE-01", detail=f"--{name} is longer than {limit} characters", cmd=cmd)
    return text


def _open_run(rt: Runtime, comp: Companion, run_id: str, cmd: str, take_over: bool) -> RunCtx:
    """The run, checked as resume checks it: open, lock held, the caller owns it, and no other
    live session holds it (unless --take-over)."""
    from tsl.state.service import _owner_check, _pull

    _pull(comp)
    ctx = RunCtx(rt, comp, run_id)
    if ctx.state["status"] == "COMPLETED":
        raise TslError(
            "E-RUN-05",
            status=f"COMPLETED ({ctx.state.get('end_reason')})",
            command=cmd,
            needed="an open run",
            hint="start a new run: the lock is already released",
        )
    ctx.assert_lock_held()
    _owner_check(rt, ctx)
    if not take_over:
        ctx.assert_session()
    return ctx


def _skill_step(ctx: RunCtx, sid: str, cmd: str) -> dict[str, Any]:
    st = next((s for s in ctx.state["steps"] if s["id"] == sid), None)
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


def _entry(rt: Runtime, me: dict[str, Any], **fields: Any) -> dict[str, Any]:
    return {**fields, "by": str(me.get("pseudonym") or "?"), "at": iso(rt.clock())}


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


def retry(
    rt: Runtime, comp: Companion, run_id: str, step: str, reason: str, take_over: bool = False
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Run a step again as a new attempt on the same inputs: its attempt never finished."""
    from tsl.identity import me as memod

    cmd = "state retry"
    why = _text(reason, "reason", REASON_MAX, cmd)
    warnings: list[dict[str, str]] = []
    ctx = _open_run(rt, comp, run_id, cmd, take_over)
    with ctx.store.local_lock():
        ctx.state = ctx.store.load()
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
        me = memod.current_me(rt)
        n = int(a["n"])
        entry = _entry(rt, me, kind="retry", step=step, attempt=n, reason=why)

        def apply(s: dict[str, Any]) -> None:
            t = next(x for x in s["steps"] if x["id"] == step)
            t["status"] = "READY"
            t["budget_used"]["rework"] += 1
            close_step(s, step)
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
        "rework_used": int(ctx.step(step)["budget_used"]["rework"]),
        "rework_max": ctx.max_rework,
    }, warnings


def rewind(
    rt: Runtime, comp: Companion, run_id: str, to: str, note: str, take_over: bool = False
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Go back to step `to` with a recorded note: it and every step after it run again."""
    from tsl.identity import me as memod

    cmd = "state rewind"
    text = _text(note, "note", NOTE_MAX, cmd)
    warnings: list[dict[str, str]] = []
    ctx = _open_run(rt, comp, run_id, cmd, take_over)
    with ctx.store.local_lock():
        ctx.state = ctx.store.load()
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
        _rework_left(ctx, st, cmd)
        me = memod.current_me(rt)
        n = int(last["n"])
        sha = approvals_md.comment_sha256(text)
        # The note is the only new input: feedback on the last attempt, as a gate's changes
        # comment is, so the next attempt starts from that attempt and reads the note.
        write_json(
            comp.path(feedback_path(run_id, to, n)),
            {
                "schema": "feedback.v1",
                "run_id": run_id,
                "step": to,
                "from_attempt": n,
                "kind": "rework",
                "gate_failures": [],
                "findings": [],
                "dropped": [],
                "must_resolve": [],
                "comment_sha256": sha,
                "comment": text,
            },
        )
        reran = [s["id"] for s in ctx.state["steps"] if s["id"] in later and s.get("attempts")]
        withdrawn = [
            str(g["id"]) for g in waiting if g["kind"] == "escalate" and g.get("step") in affected
        ]
        entry = _entry(
            rt, me, kind="rewind", step=to, attempt=n, note_sha256=sha, invalidated=reran
        )
        now = iso(rt.clock())

        def apply(s: dict[str, Any]) -> None:
            for x in s["steps"]:
                if x["id"] == to:
                    x["status"] = "READY"
                    x["budget_used"]["rework"] += 1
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
            s["status"] = "RUNNING"
            s.setdefault("recoveries", []).append(entry)

        ctx.state = ctx.store.update(apply)
        for sid in [to, *reran]:
            ctx.emit("step.invalidated", {"step": sid, "cause_step": to, "reason": "rewind"})
        if status != "RUNNING":
            ctx.emit(
                "run.status_changed", {"from": status, "to": "RUNNING", "reason_code": "resumed"}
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
        "rework_used": int(ctx.step(to)["budget_used"]["rework"]),
        "rework_max": ctx.max_rework,
    }, warnings
