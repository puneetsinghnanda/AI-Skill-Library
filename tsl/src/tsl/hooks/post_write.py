"""post-write: run the fast checks on an artifact and feed failures back (SDD-05 §5.3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tsl.hooks.dispatch import Ctx, _finish

# Tools that change part of a file: a failing fast check after one is feedback (issue #108).
# Any other tool, Write included, is taken as the whole file and rejected. hooks.json runs this
# hook for Write, Edit and NotebookEdit.
PARTIAL_EDITS = ("Edit",)
# Failing Edits in a row an attempt may make, as a multiple of retry.write, before they count as
# rejected writes: run HMS-48 needed 6 for one change. The count starts again when the checks
# pass, and the limit keeps a stop signal for an agent that only edits a file it cannot fix.
EDIT_FAILS_PER_WRITE = 3
# What a message may hold: the instructions and the budget always fit; the failures are cut.
CONTEXT_MAX = 4000
REASON_MAX = 8000


def handle(ctx: Ctx) -> tuple[str, int]:
    if ctx.tool == "AskUserQuestion":
        from tsl.hooks import post_ask

        return post_ask.handle(ctx)
    ti = ctx.data.get("tool_input") or {}
    raw = str(ti.get("file_path") or ti.get("notebook_path") or "").replace("\\", "/")
    if "artifacts/" not in raw or not raw.endswith(".md") or "/history/" in raw:
        return _finish(ctx, None)  # fast path: not an artifact
    try:
        p = Path(raw)
        if not p.is_absolute():
            p = Path(str(ctx.data.get("cwd") or ".")) / p
        root = next((q for q in p.parents if (q / "tsl.yaml").is_file()), None)
        if root is None:
            return _finish(ctx, None)
        from tsl.core.errors import TslError
        from tsl.core.paths import ARTIFACT_RE
        from tsl.core.repo import Companion
        from tsl.harness.verify import verify_artifact

        comp = Companion(root)
        rel = p.resolve().relative_to(root.resolve()).as_posix()
        m = ARTIFACT_RE.match(rel)
        if not m:
            return _finish(ctx, None)
        ctx.run_id = m.group("run_id")
        try:
            data = verify_artifact(ctx.rt, comp, rel, fast=True)
            _edits_passed(ctx, comp, m.group("step"))
            weak = " ".join(x for x in (_soft(data), _weak_claims(ctx, comp, rel)) if x)
            if not weak:
                return _finish(ctx, None)
            return _finish(
                ctx,
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PostToolUse",
                        "additionalContext": (
                            "tsl checks passed. " + weak + " Fix them now if you can: a "
                            "failing soft check lowers S2 and an unverified claim lowers S1 "
                            "at decide."
                        )[:4000],
                    }
                },
            )
        except TslError as exc:
            if exc.code == "E-CHK-01" and ctx.tool in PARTIAL_EDITS:
                return _in_progress(ctx, comp, rel, m.group("step"), exc)
            if exc.code in ("E-CHK-01", "E-SEC-01", "E-SEC-02") or exc.code.startswith("E-POL-"):
                return _block(ctx, comp, rel, m.group("step"), exc)
            if exc.code in ("E-RUN-09", "E-LOCK-02", "E-RUN-04"):
                ctx.decision, ctx.code = "feedback", exc.code
                return _finish(ctx, {"decision": "block", "reason": f"{exc.code} {exc.message}"})
            raise
    except Exception as exc:  # fail open: never lose the engineer's work
        code = getattr(exc, "code", "E-INT-01")
        ctx.decision, ctx.code = "allow", code if str(code).startswith("E-") else "E-INT-01"
        return _finish(
            ctx,
            {
                "systemMessage": f"tsl could not check {raw} ({ctx.code}); the file was "
                "kept. Run tsl doctor."
            },
        )


def _soft(data: dict[str, Any]) -> str:
    """Soft warning: soft checks that fail now (they lower S2 at decide). Never blocks."""
    failed = data.get("soft_failed") or []
    if not failed:
        return ""
    return "Soft checks that fail: " + "; ".join(f"{s['id']}: {s['detail']}" for s in failed) + "."


def _weak_claims(ctx: Ctx, comp: Any, rel: str) -> str:
    """Soft warning (B6): claims tsl decide would not count as verified. Never blocks."""
    try:
        from tsl.harness.decide_service import unverified_claims

        weak = unverified_claims(ctx.rt, comp, rel)
    except Exception:  # a warning only; decide reports the same claims
        return ""
    if not weak:
        return ""
    return (
        "Claims that will not verify: " + "; ".join(f"{w['id']}: {w['reason']}" for w in weak) + "."
    )


def _failures(exc: Any) -> tuple[list[dict[str, Any]], str]:
    """The failing gates of a check error, and one text with every gate and detail (B5)."""
    gates = [g for g in (exc.data or {}).get("gates", []) if g.get("status") == "fail"]
    parts = [
        f"{g['id']} failed: " + "; ".join(g.get("details") or [g.get("detail", "")]) for g in gates
    ]
    return gates, "; ".join(parts) if parts else str(exc.message)


def _fit(head: str, middle: str, tail: str, limit: int) -> str:
    """head + middle + tail in `limit` characters, cutting only the middle: the instructions
    and the budget around a long list of failures are never lost."""
    room = max(limit - len(head) - len(tail), 0)
    if len(middle) > room:
        middle = middle[: max(room - 1, 0)] + "…"
    return (head + middle + tail)[:limit]


def _edits_passed(ctx: Ctx, comp: Any, step: str) -> None:
    """The fast checks pass: failing Edits in a row start again from 0 (edit_fails). Written
    only when there is a count to clear; never fails the hook."""
    from tsl.orchestrator.run import RunCtx
    from tsl.state.store import latest

    try:
        ctx_run = RunCtx(ctx.rt, comp, ctx.run_id or "")
        a = latest(ctx_run.step(step))
        if a is None or not a.get("edit_fails"):
            return

        def clear(st: dict[str, Any]) -> None:
            b = latest(next(x for x in st["steps"] if x["id"] == step))
            if b is not None and b.get("edit_fails"):
                b["edit_fails"] = 0

        ctx_run.store.update(clear)
    except Exception:  # a count to clear must not turn a passing write into a hook error
        return


def _in_progress(ctx: Ctx, comp: Any, rel: str, step: str, exc: Any) -> tuple[str, int]:
    """Fast checks that fail after an Edit: feedback, not a rejection (issue #108).

    A change made in several Edits passes through versions that fail on their own: in run HMS-48
    the plan cited two new answers in one edit and listed them in a later one, and each version
    between was rejected (6 rejections, limit 4) although the final file passed. An Edit therefore
    gets the failures as context, without blocking and without using the write budget. The whole
    file is checked again by `tsl verify` before review and decide, and a Write (the whole file at
    once) is still rejected and counted. Secrets and policy breaches still block (_block).

    Failing Edits in a row are counted (attempts[-1].edit_fails, back to 0 when the checks
    pass). Past EDIT_FAILS_PER_WRITE x retry.write of them, an Edit is rejected and counted like
    a Write, so an agent that only edits a file it cannot fix still meets the write budget and
    its "run tsl decide now"."""
    from tsl.orchestrator.run import RunCtx
    from tsl.state.store import latest

    ctx_run = RunCtx(ctx.rt, comp, ctx.run_id or "")
    used: dict[str, int] = {}

    def bump(st: dict[str, Any]) -> None:
        a = latest(next(x for x in st["steps"] if x["id"] == step))
        if a is not None:
            a["edit_fails"] = int(a.get("edit_fails", 0)) + 1
            used["n"] = a["edit_fails"]

    ctx_run.store.update(bump)
    cap = EDIT_FAILS_PER_WRITE * ctx_run.retry_limits(step).get("write", 4)
    n = used.get("n", 0)
    if n > cap:
        return _block(ctx, comp, rel, step, exc, note=f"{n - 1} edits in a row failed")
    # Allowed, with the check code: telemetry tells it apart from a rejection ("feedback").
    ctx.decision, ctx.code = "allow", exc.code
    _gates, failed = _failures(exc)
    name = rel.rsplit("/", 1)[-1]
    head = (
        f"tsl fast checks fail on this version of {name} ({exc.code}; not a rejection and no "
        f"retry budget used; failing edit {n} of {cap} in a row before edits count as rejected "
        "writes). If this change needs more edits to the file, carry on and make them; otherwise "
        "fix these now. The whole file is checked again by tsl verify. Failing: "
    )
    text = _fit(head, failed, ".", CONTEXT_MAX)
    return _finish(
        ctx,
        {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}},
    )


def _block(ctx: Ctx, comp: Any, rel: str, step: str, exc: Any, note: str = "") -> tuple[str, int]:
    from tsl.orchestrator.run import RunCtx
    from tsl.state.store import latest

    gates, failed = _failures(exc)
    extra = f" ({note}; from here an edit counts as a rejected write.)" if note else ""
    if exc.code == "E-CHK-01":
        # A rejected Write counts against retry.write, per attempt (B5). retry.checks is left for
        # the decide-time retries, so a write rejected here costs no decide retry. The message
        # names the counter: an agent that read budget_used.checks (0 of 2) took "budget used up"
        # for a mistake and carried on (issue #108).
        is_h3 = any(g["id"] == "H3" for g in gates)
        ctx_run = RunCtx(ctx.rt, comp, ctx.run_id or "")
        used: dict[str, int] = {}

        def bump(st: dict[str, Any]) -> None:
            s = next(x for x in st["steps"] if x["id"] == step)
            if is_h3:
                s["budget_used"]["verifier"] += 1
                used["n"] = int(s["budget_used"]["verifier"])
                return
            a = latest(s)
            if a is None:
                return
            a["write_rejects"] = int(a.get("write_rejects", 0)) + 1
            used["n"] = a["write_rejects"]

        ctx_run.store.update(bump)
        lims = ctx_run.retry_limits(step)
        lim = lims["verifier"] if is_h3 else lims.get("write", lims["checks"])
        n = used.get("n", 0)
        if is_h3:  # the verifier budget is the step's, across its attempts
            what, where = "verifier retries for this step", f"steps[{step}].budget_used.verifier"
        else:
            what = "rejected writes in this attempt"
            where = f"steps[{step}].attempts[-1].write_rejects; not budget_used.checks"
        if n >= lim:
            extra += (
                f" Retry budget used up: {n} of {lim} {what} ({where}). Run tsl decide {rel} now."
            )
        elif n:
            extra += f" ({n} of {lim} {what}: {where}.)"
    ctx.decision, ctx.code = "feedback", exc.code
    weak = _weak_claims(ctx, comp, rel) if exc.code == "E-CHK-01" else ""
    # The budget comes before the weak-claim warning, and only the failures are cut to fit.
    tail = ". Fix it and write again." + extra + (f" {weak}" if weak else "")
    reason = _fit(f"{exc.code} ", failed, tail[: REASON_MAX // 2], REASON_MAX)
    return _finish(ctx, {"decision": "block", "reason": reason})
