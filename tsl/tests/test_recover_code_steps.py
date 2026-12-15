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
    assert git(world.product, "status", "--porcelain") == ""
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
