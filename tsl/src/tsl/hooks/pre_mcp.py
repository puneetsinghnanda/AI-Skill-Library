"""pre-mcp: MCP reads allowed; writes need a signed approval in approvals.md (SDD-05 §5.3, R-14).

While a step's skill is open, an MCP call that counts against the step is refused before it
runs with E-POL-06, whatever its class: a step has no MCP tools (issue #123).
"""

from __future__ import annotations

import fnmatch
import json
from pathlib import Path
from typing import Any

from tsl.hooks.dispatch import Ctx, active_run, allow, deny, log_tool, policy_for


def _org_mcp(ctx: Ctx) -> dict[str, Any]:
    root = ctx.env.get("CLAUDE_PLUGIN_ROOT")
    if not root:
        f = ctx.home / "cache" / "plugin-root.txt"
        root = f.read_text(encoding="utf-8").strip() if f.is_file() else ""
    p = Path(root) / "policy" / "policy.yaml"
    from tsl.core.jsonio import read_yaml

    return dict(read_yaml(p)["mcp"])


def _approved(ctx: Ctx, idx: dict[str, Any]) -> bool:
    from tsl.approvals import approvals_md
    from tsl.core.clock import parse_iso
    from tsl.identity.keys import public_key
    from tsl.identity.verify import accept, facts_from

    p = Path(idx["companion"]) / "runs" / idx["run_id"] / "approvals.md"
    if not p.is_file():
        return False
    obj = approvals_md.parse(p.read_text(encoding="utf-8"))
    payload = json.dumps(ctx.data.get("tool_input") or {}, sort_keys=True)
    for e in obj.get("entries", []):
        b = e.get("signature") or {}
        act = b.get("action") or {}
        if b.get("kind") != "external_write" or b.get("decision") != "approve":
            continue
        if act.get("tool") != ctx.tool or str(act.get("target", "")) not in payload:
            continue
        facts = public_key(
            ctx.rt, str(b.get("key_id")), online=False
        )  # no network on the hook path
        verdict, _ = accept(
            b, parse_iso(str(b["approved_at"])), [], facts_from(facts), check_roles=False
        )
        if verdict != "bad":
            return True
    return False


def _refused_in_step(ctx: Ctx, idx: dict[str, Any]) -> tuple[str, int] | None:
    """Refuse an MCP call that counts against an open step, before it runs (E-POL-06, #123).

    Any class: read, local, approved or unapproved write, or unknown. A forked step inherits the
    engineer's MCP servers (memory, the Claude app, Docs, browsers), no skill lists an MCP tool,
    and H7 fails any MCP line held against the step (E-POL-03 denied, E-POL-04 ran), both abort
    codes, so a correct step would end the run. pre-tool treats every other off-step tool the
    same way (WebFetch included). Refused through pre_tool._refuse, the only writer of
    deny/E-POL-06 lines, which H7 skips: the call never ran.

    A call that counts for no step (call_step is {}: parallel forked steps, a call naming none of
    their files, such as the main session's run loop) goes on to the normal classification, as
    H7 never sees it.
    """
    from tsl.hooks import pre_tool
    from tsl.hooks.dispatch import call_step

    if not call_step(idx, ctx):
        return None
    open_step = pre_tool._open_step(ctx, idx)
    if open_step is None:
        return None
    why = pre_tool._off_step(ctx, "", open_step)
    if why is None:
        return None
    return pre_tool._refuse(ctx, idx, f"Refused: {why}. Carry on with the step's tools")


def handle(ctx: Ctx) -> tuple[str, int]:
    idx = None
    try:
        idx = active_run(ctx)
    except Exception:
        idx = None
    try:
        if idx:
            # Before any classification: no policy list, approval check or key lookup decides
            # a call that a step made (issue #123).
            refused = _refused_in_step(ctx, idx)
            if refused is not None:
                return refused
        mcp = policy_for(ctx, idx)["mcp"] if idx else _org_mcp(ctx)
        is_read = any(
            fnmatch.fnmatch(ctx.tool, g)
            for g in [*mcp.get("local_tools", []), *mcp.get("read_tools", [])]
        )
        if is_read:
            if idx:
                log_tool(idx, ctx, ctx.tool, "allow", None)
            return allow(ctx)
        if (
            idx
            and any(fnmatch.fnmatch(ctx.tool, g) for g in mcp.get("write_tools_need_approval", []))
            and _approved(ctx, idx)
        ):
            log_tool(idx, ctx, ctx.tool, "allow", None)
            return allow(ctx)
        if idx:
            log_tool(idx, ctx, ctx.tool, "deny", "E-POL-03")
        return deny(ctx, "E-POL-03", f"Blocked: MCP write {ctx.tool} without approval")
    except Exception:
        if idx:
            return deny(
                ctx, "E-HOOK-01", "MCP call blocked: tsl did not answer while a run is active"
            )
        return deny(
            ctx, "E-POL-03", f"Blocked: MCP write {ctx.tool} without approval (policy unavailable)"
        )
