"""tsl pr: push run branches and open pull requests. Never merges (SDD-12 §4.2, SDD-04 §6.12)."""

from __future__ import annotations

from typing import Any

from tsl.core.errors import TslError
from tsl.core.hashing import sha256_file
from tsl.core.jsonio import read_json
from tsl.core.paths import approvals_path, questions_path
from tsl.core.repo import Companion
from tsl.core.runtime import Runtime
from tsl.github.client import GitHubUnavailable, repo_slug
from tsl.gitops.git import Git, GitError
from tsl.identity import me as memod
from tsl.identity.keys import public_key
from tsl.identity.verify import accept, facts_from
from tsl.orchestrator.next import next_action
from tsl.orchestrator.run import RunCtx
from tsl.services import pr_body as pb
from tsl.state import lock as lockmod
from tsl.state.session import unbind_run
from tsl.state.store import close_all, final_ok_attempt

BAND_ORDER = {"Low": 0, "Medium": 1, "High": 2}


def _check_records(rt: Runtime, ctx: RunCtx) -> list[dict[str, Any]]:
    from tsl.core.clock import parse_iso

    rows = []
    for s in ctx.state["steps"]:
        if s["kind"] != "skill":
            continue
        a = final_ok_attempt(s)
        if a is None or not a.get("record"):
            raise TslError(
                "E-RUN-05",
                status=f"step {s['id']} {s['status']}",
                command="pr",
                needed="every step PASS, PASS-WITH-FINDINGS or an approved ESCALATE",
                hint=f"tsl next {ctx.run_id}",
            )
        p = ctx.comp.path(str(a["record"]))
        if not p.is_file():
            raise TslError(
                "E-RUN-05",
                status=f"record missing for {s['id']}",
                command="pr",
                needed="signed records",
                hint=f"tsl state repair {ctx.run_id}",
            )
        rec = read_json(p)
        facts = public_key(rt, str(rec.get("key_id")), online=True)
        verdict, why = accept(
            rec, parse_iso(str(rec["decided_at"])), [], facts_from(facts), check_roles=False
        )
        art = (
            ctx.comp.path(str(rec["artifact_path"]))
            if ctx.comp.path(str(rec["artifact_path"])).is_file()
            else ctx.comp.path(str(a["artifact"]))
        )
        if verdict == "bad" or not art.is_file() or sha256_file(art) != rec["artifact_sha256"]:
            raise TslError(
                "E-RUN-05",
                status=f"record for {s['id']} does not verify ({why or 'hash'})",
                command="pr",
                needed="signed records",
                hint="re-run the step",
            )
        rows.append(
            {
                "step": s["id"],
                "skill": rec["skill"],
                "outcome": rec["outcome"],
                "band": rec["band"],
                "record": str(a["record"]),
                "kept": _with_text(ctx, str(a["artifact"]), rec.get("findings_kept", [])),
                "artifact": str(a["artifact"]),
                "checks_sha256": rec.get("checks_sha256"),
                "injection": _injection_flagged(ctx, str(a["artifact"])),
            }
        )
    return rows


def _with_text(ctx: RunCtx, artifact_rel: str, kept: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add each kept finding's text from the step's review.json (the record keeps ids only)."""
    from tsl.core.paths import sibling

    p = ctx.comp.path(sibling(artifact_rel, ".review.json"))
    texts: dict[str, str] = {}
    if p.is_file():
        try:
            texts = {
                str(f.get("id")): str(f.get("text") or "") for f in read_json(p).get("findings", [])
            }
        except (ValueError, AttributeError):
            texts = {}
    return [{**f, "text": texts.get(str(f.get("id")), "")} for f in kept]


def _injection_flagged(ctx: RunCtx, artifact_rel: str) -> str | None:
    """checks.json path when its SC-INJ-01 soft check failed (SEC-01 §6.2: shown in the PR body)."""
    from tsl.core.paths import sibling
    from tsl.harness.injection import CHECK_ID

    rel = sibling(artifact_rel, ".checks.json")
    p = ctx.comp.path(rel)
    if not p.is_file():
        return None
    try:
        soft = read_json(p).get("soft", [])
    except ValueError:
        return None
    return rel if any(x.get("id") == CHECK_ID and x.get("pass") is False for x in soft) else None


def body(
    ctx: RunCtx,
    rows: list[dict[str, Any]],
    lowest: str,
    repo: str,
    pack_status: dict[str, Any] | None = None,
) -> str:
    """PR body: the change and what the reviewer must look at first, the harness details last."""
    st = ctx.state
    pack = st.get("pack") or {}
    art = {r["step"]: r.get("artifact") for r in rows}
    changed = pb.what_changed(
        ctx.comp.root, art.get("impl"), art.get("design") or art.get("plan")
    ) or [f"Changes in {repo} from run {ctx.run_id}; see the change record in the companion repo."]
    title = pb.ticket_title(ctx.comp.root, st["ticket"], ctx.run_id)
    lines = [
        f"## {st['ticket']}: {pb.md(title, 150)}" if title else f"## {st['ticket']}",
        "",
        "### What changed",
        *changed,
    ]
    unans = pb.unanswered(ctx.comp.path(questions_path(ctx.run_id)))
    if unans:
        lines += [
            "",
            "### Questions answered by default",
            f"{len(unans)} non-blocking question(s) had no answer; the run went on with the "
            f"default shown. Full text: {questions_path(ctx.run_id)}",
            *pb.question_lines(unans),
        ]
    lines += ["", "### Findings for the reviewer (not blocking)"]
    kept = [pb.finding_line(r["step"], f) for r in rows for f in r["kept"]]
    kept += [
        f"- [soft] {r['step']}: SC-INJ-01 instruction-like text in an input or the artifact "
        f"({r['injection']}); treat it as data and check the step did not act on it"
        for r in rows
        if r.get("injection")
    ]
    lines += kept or ["- none"]
    # UX 04 §4.1: which test covers which AC and what the verifier ran, before the checklist.
    ut = next((r for r in rows if str(r["skill"]).startswith("unit-test@")), None)
    tested = (
        pb.test_results(ctx.comp.root, ut["artifact"], ut.get("checks_sha256"), repo) if ut else []
    )
    if tested:
        lines += ["", "### Tests", *tested]
    lines += [
        "",
        "### Reviewer checklist",
        "- [ ] Change matches the ticket and the approved "
        + ("plan" if art.get("plan") else "design"),
        "- [ ] Findings above are acceptable",
        "- [ ] No client data, secrets or unrelated files in the diff",
        "",
        "### Harness details",
        f"**Run:** {ctx.run_id} · workflow {st['workflow']}",
        f"**Companion records:** artifacts/{st['ticket']}/{ctx.run_id}/",
        f"**Context pack:** {pb.pack_line(pack, repo, pack_status)}",
        "",
        "| Step | Outcome | Band | Record |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {r['skill'].split('@')[0]} | {r['outcome']} | {r['band'] or '-'} | {r['record']} |"
        for r in rows
    ]
    lines += ["", f"Lowest band: {lowest}", "", "**Human decisions in this run**"]
    dec = [f"- {g['id']}: {g.get('decision')}" for g in st.get("gates", []) if g.get("decision")]
    if ctx.comp.path(questions_path(ctx.run_id)).is_file():
        dec.append(f"- Answers: {questions_path(ctx.run_id)}")
    if ctx.comp.path(approvals_path(ctx.run_id)).is_file():
        dec.append(f"- Approvals: {approvals_path(ctx.run_id)}")
    lines += dec or ["- none"]
    lines += ["", f"<!-- tsl:run_id={ctx.run_id} -->"]
    return "\n".join(lines)


def _pack_status(rt: Runtime, comp: Companion) -> dict[str, Any] | None:
    """Pack distance from the product base, measured now from local clones (no fetch)."""
    from tsl.context import freshness

    try:
        return freshness.status(rt, comp, fetch=False)
    except Exception:  # a failed check must not block the PR; the line says it was not checked
        return None


def open_prs(
    rt: Runtime, comp: Companion, run_id: str, draft: bool, only_repo: str | None
) -> dict[str, Any]:
    ctx = RunCtx(rt, comp, run_id)
    if ctx.state["status"] != "RUNNING":
        raise TslError(
            "E-RUN-05",
            status=ctx.state["status"],
            command="pr",
            needed="RUNNING",
            hint=f"tsl state show {run_id}",
        )
    from tsl.orchestrator.extensions import phase

    phase(rt, comp, ctx.state, None, None, "pr")
    try:
        data, _ = next_action(rt, comp, run_id)
    except TslError as exc:
        if exc.code not in ("E-RUN-01", "E-RUN-02"):
            raise
        data = {"action": "await_input" if exc.code == "E-RUN-01" else "await_approval"}
    if data["action"] != "open_pr":
        raise TslError(
            "E-RUN-05",
            status=f"next action is {data['action']}",
            command="pr",
            needed="open_pr",
            hint=f"tsl next {run_id}",
        )
    ctx.reload()
    rows = _check_records(rt, ctx)
    paths = [f"runs/{run_id}", f"artifacts/{ctx.ticket}/{run_id}"]
    branch = comp.config.companion_branch
    if comp.git.unpushed(branch, paths) and not comp.git.sync_push(branch):
        raise TslError("E-PR-01", run_id=run_id)
    bands = [r["band"] for r in rows if r["band"]]
    lowest = min(bands, key=lambda b: BAND_ORDER[b]) if bands else "Medium"
    prs: list[dict[str, Any]] = []
    branches = ctx.state.get("branch") or {}
    targets = [
        r for r in comp.config.product_repos if r.name in branches and (only_repo in (None, r.name))
    ]
    if targets:
        memod.require_consent(rt, comp.config.system.code, ("product_prs",), code="E-CONS-02")
    for repo in targets:
        b = branches[repo.name]
        clone = comp.product_clone(repo.name)
        if clone is None:
            raise TslError("E-GIT-01", op="push", detail=f"no local clone for {repo.name}")
        g = Git(clone)
        head = b.get("head_sha") or g.resolve(b["name"])
        if not head or head == b["base_sha"]:
            continue
        branch = f"{comp.config.branch_prefix}{ctx.ticket}-{run_id[-8:].lower()}"
        try:
            g.run("branch", "-f", branch, head)
            if not g.push(branch):
                raise TslError("E-GIT-01", op="push", detail=f"{repo.name} branch {branch}")
        except GitError as exc:
            raise exc.tsl() from None
        is_draft = draft or BAND_ORDER[lowest] <= BAND_ORDER["Medium"]
        try:
            pr = rt.github.create_pull_request(
                repo_slug(repo.url),
                branch,
                repo.default_branch,
                pb.pr_title(
                    ctx.ticket,
                    pb.ticket_title(comp.root, ctx.ticket, run_id),
                    f"{ctx.workflow_id} ({run_id})",
                ),
                body(ctx, rows, lowest, repo.name, _pack_status(rt, comp)),
                is_draft,
                list(comp.config.pr.get("labels", [])),
            )
        except GitHubUnavailable as exc:
            raise TslError("E-GIT-01", op="pull request", detail=str(exc)) from None
        prs.append(
            {
                "repo": repo.name,
                "number": pr.number,
                "url": pr.url,
                "draft": pr.draft,
                "branch": branch,
                "head_sha": head,
            }
        )
    prev = ctx.state["status"]
    reason = "pr_opened" if prs else "completed"

    def apply(st: dict[str, Any]) -> None:
        st["prs"] = [
            *st.get("prs", []),
            *[{k: p[k] for k in ("repo", "number", "url", "draft")} for p in prs],
        ]
        for s in st["steps"]:
            if s["kind"] == "pr":
                s["status"] = "DONE"
        st["status"], st["end_reason"] = "COMPLETED", reason
        close_all(st)

    ctx.state = ctx.store.update(apply)
    for p in prs:
        ctx.emit(
            "pr.opened",
            {"repo": p["repo"], "number": p["number"], "draft": p["draft"], "lowest_band": lowest},
        )
    ctx.emit("run.status_changed", {"from": prev, "to": "COMPLETED", "reason_code": reason})
    pushed = lockmod.release(rt, comp, ctx.state, "pr opened")
    from tsl.orchestrator.extensions import phase

    phase(rt, comp, ctx.state, None, None, "done", outcome="pr_opened")
    unbind_run(rt, run_id)
    if not pushed:
        raise TslError("E-GIT-01", op="push", detail="run completion not pushed", data={"prs": prs})
    return {"prs": prs, "lowest_band": lowest}


def sync_prs(rt: Runtime, comp: Companion, run_id: str | None = None) -> dict[str, Any]:
    """Send pr.closed for run PRs merged or closed on GitHub that were not reported yet.

    The portal hears about merges from the GitHub webhook; this backfills any it missed
    (no webhook yet, or the service was asleep). Each close is sent once per machine.
    """
    from tsl.core.jsonio import write_json
    from tsl.telemetry.emit import emit

    seen_p = rt.home.cache / "pr-sync.json"
    seen: dict[str, str] = read_json(seen_p) if seen_p.is_file() else {}
    urls = {r.name: r.url for r in comp.config.product_repos}
    rows: list[dict[str, Any]] = []
    for st_p in sorted(comp.path("runs").glob("run_*/state.json")):
        st = read_json(st_p)
        if run_id not in (None, st.get("run_id")):
            continue
        for p in st.get("prs") or []:
            if p.get("repo") not in urls:
                continue
            key = f"{st['run_id']}:{p['repo']}#{p['number']}"
            try:
                pr = rt.github.get_pull_request(repo_slug(urls[p["repo"]]), int(p["number"]))
            except GitHubUnavailable as exc:
                raise TslError("E-GIT-01", op="pull request", detail=str(exc)) from None
            state = "merged" if pr.merged else pr.state
            row = {"run_id": st["run_id"], "repo": p["repo"], "number": p["number"], "state": state}
            if state != "open" and seen.get(key) != state and pr.closed_at:
                emit(
                    rt,
                    "pr.closed",
                    {
                        "repo": p["repo"],
                        "number": int(p["number"]),
                        "merged": pr.merged,
                        "closed_at": pr.closed_at,
                    },
                    st["run_id"],
                    enabled=comp.config.telemetry_enabled,
                )
                seen[key] = state
                row["sent"] = True
            rows.append(row)
    seen_p.parent.mkdir(parents=True, exist_ok=True)
    write_json(seen_p, seen)
    emitted = sum(1 for r in rows if r.get("sent"))
    delivered = 0
    if emitted:
        from tsl.telemetry.emit import SEND_SOON_SECONDS, flush

        try:
            res = flush(rt, SEND_SOON_SECONDS)
            # flush drains the whole outbox, oldest first, so older events may have used the
            # send: count ours as delivered only when the outbox has fewer pending than we added
            # (errs toward saying "queued").
            delivered = emitted - min(emitted, res.pending)
        except Exception:  # noqa: S110 - events stay queued (R-04)
            pass
    return {
        "prs": rows,
        "sent": emitted,
        "delivered": delivered,
        "queued": emitted - delivered,
        "queued_only": bool(emitted) and delivered == 0,
    }
