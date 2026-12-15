"""Post-write hook: a change made in several Edits is not rejected on its in-between versions, and
every budget message names the counter it used (issue #108, run HMS-48)."""

from __future__ import annotations

import json
from typing import Any

from e2e_steps import SESSION, do_req_step, hook, next_action, start_run
from helpers import World


def _change(w: World, art: str, text: str, tool: str) -> str:
    """What Claude does for one Edit or Write: pre-tool hook, the change, post-write hook.

    The test workflow's requirement-review step lists Write but not Edit (change-plan, where
    HMS-48 happened, lists both), so an Edit skips the pre-tool hook: post-write does not
    depend on it."""
    target = str(w.companion / art)
    if tool == "Write":
        out, code = hook(
            w,
            "pre-tool",
            {
                "hook_event_name": "PreToolUse",
                "tool_name": tool,
                "tool_input": {"file_path": target},
            },
        )
        assert out == "" and code == 0, out
    (w.companion / art).write_text(text, encoding="utf-8")
    out, code = hook(
        w,
        "post-write",
        {"hook_event_name": "PostToolUse", "tool_name": tool, "tool_input": {"file_path": target}},
    )
    assert code == 0
    return out


def _attempt(w: World, run_id: str) -> dict[str, Any]:
    state = json.loads((w.companion / f"runs/{run_id}/state.json").read_text(encoding="utf-8"))
    step = state["steps"][0]
    return {"step": step["id"], "budget_used": step["budget_used"], **step["attempts"][-1]}


def _broken(text: str) -> str:
    """The artifact without its Unknown section heading: H2 fails (E-CHK-01)."""
    assert "## Unknown" in text
    return text.replace("## Unknown", "## Not yet sorted", 1)


def _written(world: World) -> tuple[str, str, str]:
    run_id = start_run(world)
    art = do_req_step(world, run_id, until="written")["artifact"]
    return run_id, art, (world.companion / art).read_text(encoding="utf-8")


def test_a_change_in_several_edits_is_not_rejected_on_its_way(world: World) -> None:
    run_id, art, good = _written(world)
    # Edit 1 leaves the file failing on its own (as HMS-48's plan cited answers it had not
    # listed yet): feedback, no block, no budget.
    out = _change(world, art, _broken(good), "Edit")
    msg = json.loads(out)
    assert "decision" not in msg, msg
    ctx = msg["hookSpecificOutput"]["additionalContext"]
    assert ctx.startswith("tsl fast checks fail on this version of req.md (E-CHK-01")
    assert "failing edit 1 of 12 in a row" in ctx
    assert "not a rejection" in ctx and "H2 failed" in ctx and "carry on" in ctx
    out = _change(world, art, _broken(good) + "\n", "Edit")  # still in between
    assert "decision" not in json.loads(out)
    # The last Edit completes the change: it passes, and nothing was counted.
    assert _change(world, art, good, "Edit") == ""
    a = _attempt(world, run_id)
    assert int(a.get("write_rejects", 0)) == 0
    assert a["budget_used"]["checks"] == 0


def test_a_rejected_write_names_its_budget_and_count(world: World) -> None:
    run_id, art, good = _written(world)
    step = _attempt(world, run_id)["step"]
    out = json.loads(_change(world, art, _broken(good), "Write"))
    assert out["decision"] == "block"
    where = f"steps[{step}].attempts[-1].write_rejects; not budget_used.checks"
    assert f"(1 of 4 rejected writes in this attempt: {where}.)" in out["reason"]
    for _ in range(2):
        _change(world, art, _broken(good), "Write")
    out = json.loads(_change(world, art, _broken(good), "Write"))
    assert out["decision"] == "block"
    assert (
        f"Retry budget used up: 4 of 4 rejected writes in this attempt ({where}). "
        f"Run tsl decide {art} now."
    ) in out["reason"]
    a = _attempt(world, run_id)
    assert a["write_rejects"] == 4 and a["budget_used"]["checks"] == 0


def test_tsl_next_shows_the_write_budget(world: World) -> None:
    run_id, art, good = _written(world)
    _change(world, art, _broken(good), "Write")
    code, env = next_action(world, run_id)
    assert code == 0, env
    budget = env["data"]["budget"]
    assert budget["write"] == "1/4", budget
    assert budget["checks"] == "0/2"


def test_a_secret_added_by_an_edit_still_blocks(world: World) -> None:
    _run_id, art, good = _written(world)
    canary = "AKIA" + "Z" * 16  # generated at run time, never committed (TC-SEC-004)
    out = json.loads(_change(world, art, good + f"\nkey {canary}\n", "Edit"))
    assert out["decision"] == "block" and out["reason"].startswith("E-SEC-01"), out


def test_edits_that_keep_failing_end_up_counted_like_writes(world: World) -> None:
    # An agent that only edits a file it cannot fix still meets the write budget.
    run_id, art, good = _written(world)
    bad = _broken(good)
    for i in range(12):
        msg = json.loads(_change(world, art, bad + "\n" * i, "Edit"))
        assert "decision" not in msg, (i, msg)
    msg = json.loads(_change(world, art, bad + "\n" * 12, "Edit"))
    assert msg["decision"] == "block", msg
    assert (
        "12 edits in a row failed; from here an edit counts as a rejected write" in (msg["reason"])
    )
    assert "(1 of 4 rejected writes in this attempt" in msg["reason"]
    a = _attempt(world, run_id)
    assert a["edit_fails"] == 13 and a["write_rejects"] == 1


def test_only_edit_gets_feedback(world: World) -> None:
    # Any other tool the hook sees (Write, NotebookEdit) is taken as the whole file: rejected.
    _run_id, art, good = _written(world)
    assert "decision" not in json.loads(_change(world, art, _broken(good), "Edit"))
    assert json.loads(_change(world, art, _broken(good), "NotebookEdit"))["decision"] == "block"


def test_a_passing_version_starts_the_count_again(world: World) -> None:
    # A long but correct change: failing edits, a passing version, more failing edits. The cap
    # is for edits failing in a row, so none of them is rejected (Sparsh, PR #112).
    run_id, art, good = _written(world)
    bad = _broken(good)
    for i in range(8):
        assert "decision" not in json.loads(_change(world, art, bad + "\n" * i, "Edit"))
    assert _change(world, art, good, "Edit") == ""
    assert _attempt(world, run_id)["edit_fails"] == 0
    for i in range(8):
        msg = json.loads(_change(world, art, bad + "\n" * i, "Edit"))
        assert "decision" not in msg, (i, msg)
    a = _attempt(world, run_id)
    assert a["edit_fails"] == 8 and int(a.get("write_rejects", 0)) == 0


def test_long_failures_never_push_out_the_instructions() -> None:
    from tsl.hooks.post_write import _fit

    text = _fit("Do this: ", "x" * 10_000, " Budget: 4 of 4.", 200)
    assert len(text) == 200
    assert text.startswith("Do this: x") and text.endswith("…" + " Budget: 4 of 4.")
    assert _fit("a", "b", "c", 10) == "abc"


def test_a_feedback_edit_is_logged_as_allowed_with_the_check_code(world: World) -> None:
    _run_id, art, good = _written(world)
    _change(world, art, _broken(good), "Edit")
    log = world.rt("eng", SESSION).home.root / "logs/hook.log"
    last = json.loads(log.read_text(encoding="utf-8").strip().splitlines()[-1])
    assert last["event"] == "post-write" and last["tool_name"] == "Edit"
    assert last["decision"] == "allow" and last["code"] == "E-CHK-01"


def test_a_decided_attempt_shows_no_write_budget_used() -> None:
    # tsl next opens the next attempt with 0; a decided attempt's count is not carried over.
    from tsl.orchestrator.next import _budget

    class Ctx:
        def __init__(self, attempt: dict[str, Any]) -> None:
            self.attempt = attempt

        def retry_limits(self, sid: str) -> dict[str, int]:
            return {"checks": 2, "review": 2, "verifier": 3, "write": 4, "record": 2}

        def step(self, sid: str) -> dict[str, Any]:
            return {"budget_used": {"checks": 1}, "attempts": [self.attempt]}

    open_ = {"n": 1, "decided_at": None, "write_rejects": 3}
    assert _budget(Ctx(open_), "plan")["write"] == "3/4"  # type: ignore[arg-type]
    done = {"n": 1, "decided_at": "2026-12-15T10:00:00Z", "write_rejects": 4}
    assert _budget(Ctx(done), "plan") == {  # type: ignore[arg-type]
        "checks": "1/2",
        "review": "0/2",
        "verifier": "0/3",
        "write": "0/4",
    }
