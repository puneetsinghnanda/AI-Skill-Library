"""Issue #123: an MCP call inside an open step is refused before it runs, and the run goes on.

A forked step session inherits the engineer's MCP servers (Claude Code's memory, the app's own
tools, Docs, browsers). Before the fix, pre-mcp denied an unclassified one with E-POL-03, or
allowed a read or app tool that H7 then failed as E-POL-04; both are abort codes, so a correct
step ended the run. Now every MCP call that counts against an open step is refused with
E-POL-06, whatever its class, as pre-tool refuses any other off-step tool.
"""

from __future__ import annotations

import json

import pytest

from e2e_steps import SESSION, do_req_step, start_run
from helpers import World
from test_tool_log_window import _h7
from tsl.hooks.dispatch import run as run_hook


def _mcp(world: World, tool: str, tool_input: dict[str, object] | None = None) -> str | None:
    """Send one MCP call through the pre-mcp hook; the deny reason, or None when allowed."""
    rt = world.rt("eng", SESSION)
    payload = {
        "session_id": SESSION,
        "cwd": str(world.companion),
        "tool_name": tool,
        "tool_input": tool_input or {},
    }
    out, code = run_hook(
        "pre-mcp", json.dumps(payload), env=rt.env, home=rt.home.root, rt_factory=lambda: rt
    )
    assert code == 0
    return json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] if out else None


def _log(world: World, run_id: str) -> list[dict[str, object]]:
    p = world.companion / "runs" / run_id / "tool-log.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def _decide(world: World, artifact: str) -> dict[str, object]:
    world.cli(
        ["review", "record", artifact, "--unavailable", "not under test", "--json"],
        session=SESSION,
    )
    _code, dec, _, err = world.cli(["decide", artifact, "--json"], session=SESSION)
    assert dec is not None, err
    return dict(dec["data"])


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__memory__memory_list",  # the call in the issue's run (memory: local_tools)
        "mcp__ccd_turn__update_plan",  # the Claude app's own tool
        "mcp__jira__get_issue",  # a read tool
        "mcp__wiki__rename_space",  # an unknown tool, treated as an unapproved write
        "mcp__claude_ai_Claude_Docs__guide",  # an inherited server no policy list names
    ],
)
def test_mcp_call_in_an_open_step_is_refused_and_the_run_goes_on(world: World, tool: str) -> None:
    run_id = start_run(world)
    res = do_req_step(world, run_id, until="written")

    reason = _mcp(world, tool)

    assert reason is not None and reason.startswith(f"E-POL-06 Refused: tool {tool} "), reason
    line = _log(world, run_id)[-1]
    assert (line["tool"], line["decision"], line["code"], line["step"]) == (
        tool,
        "deny",
        "E-POL-06",
        "req",
    )
    h7 = _h7(world, res["artifact"])
    assert h7["status"] == "pass", h7
    assert _decide(world, res["artifact"])["outcome"] != "ABORT"


def test_an_unapproved_mcp_write_between_steps_is_still_denied(world: World) -> None:
    run_id = start_run(world)

    reason = _mcp(world, "mcp__wiki__rename_space")

    assert reason == "E-POL-03 Blocked: MCP write mcp__wiki__rename_space without approval"
    line = _log(world, run_id)[-1]
    assert (line["decision"], line["code"]) == ("deny", "E-POL-03")


def test_memory_tools_are_allowed_between_steps(world: World) -> None:
    run_id = start_run(world)

    assert _mcp(world, "mcp__memory__memory_list") is None
    line = _log(world, run_id)[-1]
    assert (line["tool"], line["decision"], line["code"]) == (
        "mcp__memory__memory_list",
        "allow",
        None,
    )


def test_a_call_that_counts_for_no_step_is_classified_as_before(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Parallel forked steps: a call naming none of their files (the main session's run loop)
    # counts for no step, so H7 never sees it and pre-mcp must not refuse it.
    import tsl.hooks.dispatch as dispatch

    run_id = start_run(world)
    do_req_step(world, run_id, until="written")
    monkeypatch.setattr(dispatch, "call_step", lambda idx, ctx: {})

    assert _mcp(world, "mcp__jira__get_issue", {"issueKey": "ABC-142"}) is None
    assert _mcp(world, "mcp__wiki__rename_space") == (
        "E-POL-03 Blocked: MCP write mcp__wiki__rename_space without approval"
    )
