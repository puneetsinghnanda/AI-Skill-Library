"""Recovery on a code step (issue #110): the product repo never keeps a replaced attempt's work
in the way, and never loses it."""

from __future__ import annotations

import json
from typing import Any

from e2e_steps import SESSION
from helpers import World, git, review_json
from test_e2e_code import _code_run


def _cli(world: World, *args: str, user: str = "eng") -> tuple[int, dict[str, Any]]:
    code, env, _, err = world.cli([*args, "--json"], user=user, session=SESSION)
    assert env is not None, err
    return code, env


def _state(world: World, run_id: str) -> dict[str, Any]:
    text = (world.companion / f"runs/{run_id}/state.json").read_text(encoding="utf-8")
    data: dict[str, Any] = json.loads(text)
    return data


def test_a_retried_code_step_starts_clean_and_keeps_its_edits_in_stash(world: World) -> None:
    run_id, _info = _code_run(world)  # impl edited orders.js, never decided
    assert git(world.product, "status", "--porcelain")
    code, env = _cli(world, "state", "retry", run_id, "--step", "impl", "--reason", "crashed")
    assert code == 0, env
    assert env["data"]["stashed"] == ["sample-orders"]
    # the engineer's local .env stays where it is; only the attempt's work is set aside
    assert git(world.product, "status", "--porcelain") == "?? .env"
    stash = git(world.product, "stash", "list")
    assert f"tsl {run_id}: impl a1" in stash
    assert "history: newest first" in git(world.product, "stash", "show", "-p", "stash@{0}")


def test_going_back_past_a_committed_code_step_moves_the_branch_and_keeps_the_commit(
    world: World,
) -> None:
    run_id, info = _code_run(world)
    art = info["artifact"]
    assert world.cli(["verify", art, "--gates", "H3", "--json"], session=SESSION)[0] == 0
    _, pkg, _, _ = world.cli(["review", "prepare", art, "--json"], session=SESSION)
    assert pkg is not None
    package = json.loads((world.companion / pkg["data"]["package_path"]).read_text())
    world.cli(
        ["review", "record", art, "--json"],
        session=SESSION,
        stdin=review_json(package, rubric_ids=["IM-R1"], score=2),
    )
    _, dec, _, _ = world.cli(["decide", art, "--json"], session=SESSION)
    assert dec is not None and dec["data"]["action"] == "pause_approval", dec
    appr = world.companion / f"runs/{run_id}/approvals.md"
    appr.write_text(
        appr.read_text().replace(
            "decision:          # approve | reject | changes | abort", "decision: approve"
        )
    )
    git(world.companion, "commit", "-qam", "decision")
    git(world.companion, "push", "-q", "origin", "main")
    code, env = _cli(world, "gate", run_id, "approve", "--gate", dec["data"]["gate"], user="tl")
    assert code == 0, env
    world.sync_companion()
    assert _cli(world, "state", "resume", run_id)[0] == 0
    branch = _state(world, run_id)["branch"]["sample-orders"]
    old_head, base = branch["head_sha"], branch["base_sha"]
    assert old_head != base  # impl's checkpoint commit is on the run branch
    code, env = _cli(world, "state", "rewind", run_id, "--to", "impl", "--note", "smaller change")
    assert code == 0, env
    moved = env["data"]["branches_moved"]
    assert moved == [
        {
            "repo": "sample-orders",
            "moved_to": base,
            "kept_at": f"refs/tsl/replaced/{run_id}/impl-a1",
        }
    ]
    assert git(world.product, "rev-parse", "HEAD") == base
    assert git(world.product, "rev-parse", f"refs/tsl/replaced/{run_id}/impl-a1") == old_head
    assert _state(world, run_id)["branch"]["sample-orders"]["head_sha"] == base


# ------------------------------------------------------------------ review of #115
def test_cancel_leaves_the_clone_and_a_new_run_waits_for_the_developer(world: World) -> None:
    from e2e_steps import next_action, start_run

    run_id, _info = _code_run(world)  # impl edited orders.js and died
    code, env = _cli(world, "state", "cancel", run_id, "--reason", "start again")
    assert code == 0, env
    assert "stashed" not in env["data"]
    assert env["data"]["branches"] == {"sample-orders": f"tsl/ABC-150/{run_id}"}
    assert "M api/src/routes/orders.js" in git(world.product, "status", "--porcelain")
    assert not git(world.product, "stash", "list")  # the developer's call, not tsl's
    new = start_run(world, "code-change", "ABC-150")  # the lock was freed at once
    _, env = next_action(world, new)
    assert env["code"] == "E-GIT-01", env
    assert "(api/src/routes/orders.js)" in env["message"]  # the whole name, column kept
    git(world.product, "stash", "push", "-q")  # the developer sets it aside
    _, nxt = next_action(world, new)
    assert nxt["data"]["action"] == "run_skill", nxt
    assert git(world.product, "rev-parse", "--abbrev-ref", "HEAD") == f"tsl/ABC-150/{new}"
    orders = (world.product / "api/src/routes/orders.js").read_text(encoding="utf-8")
    assert "history: newest first" not in orders  # not the cancelled run's half-done code


def test_a_new_run_never_starts_on_uncommitted_product_changes(world: World) -> None:
    from e2e_steps import next_action, start_run

    run_id = start_run(world, "code-change", "ABC-150")
    target = world.product / "api/src/routes/orders.js"
    target.write_text(target.read_text(encoding="utf-8") + "// left over\n", encoding="utf-8")
    _, env = next_action(world, run_id)
    assert env["code"] == "E-GIT-01", env
    assert "uncommitted changes" in env["message"] and "stash -u" in (env["next"] or "")


def test_gate_changes_replace_the_feedback_and_a_rewind_keeps_it(world: World) -> None:
    from tsl.core.repo import Companion
    from tsl.state.recover import rework_feedback

    comp = Companion(world.companion)
    p = world.companion / "runs/run_x/feedback/req.a1.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    decided = {
        "schema": "feedback.v1",
        "run_id": "run_x",
        "step": "req",
        "from_attempt": 1,
        "kind": "review",
        "gate_failures": [],
        "findings": [{"id": "F-1"}],
        "dropped": [],
        "must_resolve": ["F-1"],
    }
    p.write_text(json.dumps(decided), encoding="utf-8")
    rework_feedback(comp, "run_x", "req", 1, "approver says", "0" * 64)  # a gate's changes
    fb = json.loads(p.read_text(encoding="utf-8"))
    assert fb["kind"] == "rework" and fb["findings"] == [] and fb["must_resolve"] == []
    p.write_text(json.dumps(decided), encoding="utf-8")
    rework_feedback(comp, "run_x", "req", 1, "rewind note", "1" * 64, keep=True)
    fb = json.loads(p.read_text(encoding="utf-8"))
    assert fb["must_resolve"] == ["F-1"] and fb["comment"] == "rewind note"


def test_a_partial_rewind_says_what_was_already_done(world: World, monkeypatch: Any) -> None:
    from tsl.core.errors import TslError
    from tsl.state import recover

    run_id, _info = _code_run(world)

    def half(ctx: Any, label: str, done: list[str] | None = None) -> list[str]:
        if done is not None:
            done.append("sample-orders stashed (git stash list: tsl run: x)")
        raise TslError("E-GIT-01", op="stash", detail="second repo failed")

    monkeypatch.setattr(recover, "_set_aside", half)
    before = _state(world, run_id).get("recoveries", [])
    _, env = _cli(world, "state", "rewind", run_id, "--to", "impl", "--note", "smaller")
    assert env["code"] == "E-GIT-01", env
    assert "already done: sample-orders stashed" in env["message"]
    assert "run state unchanged" in env["message"]
    assert _state(world, run_id).get("recoveries", []) == before


def test_retry_and_rewind_never_touch_another_branch(world: World) -> None:
    # tsl changes git only on the run's own branch: a clone switched to another branch is the
    # developer's, so retry and rewind refuse before any stash or reset (#110).
    run_id, _info = _code_run(world)
    git(world.product, "switch", "-q", "-c", "my-experiment")
    head = git(world.product, "rev-parse", "HEAD")
    for args in (
        ("state", "retry", run_id, "--step", "impl", "--reason", "crashed"),
        ("state", "rewind", run_id, "--to", "impl", "--note", "smaller"),
    ):
        _, env = _cli(world, *args)
        assert env["code"] == "E-RUN-05", env
        text = json.dumps(env)
        assert "sample-orders is on my-experiment" in text
        assert f"switch tsl/ABC-150/{run_id}" in text
    assert git(world.product, "rev-parse", "--abbrev-ref", "HEAD") == "my-experiment"
    assert git(world.product, "rev-parse", "HEAD") == head
    assert not git(world.product, "stash", "list")  # nothing set aside
    assert "M api/src/routes/orders.js" in git(world.product, "status", "--porcelain")
