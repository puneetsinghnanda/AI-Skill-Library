"""Recover a run after a step failed (issue #110, SDD-02 §8.3): retry a step whose attempt never
finished, as a new attempt on the same inputs; go back to an earlier step with a recorded note,
which re-runs it and every step after it. Neither command changes a step's inputs."""

from __future__ import annotations

import json
from typing import Any

from e2e_steps import SESSION, do_req_step, next_action, start_run
from helpers import World, git
from tsl.approvals import approvals_md


def _cli(world: World, *args: str, user: str = "eng") -> tuple[int, dict[str, Any]]:
    code, env, _, err = world.cli([*args, "--json"], user=user, session=SESSION)
    assert env is not None, err
    return code, env


def _state(world: World, run_id: str) -> dict[str, Any]:
    text = (world.companion / f"runs/{run_id}/state.json").read_text(encoding="utf-8")
    data: dict[str, Any] = json.loads(text)
    return data


def _step(world: World, run_id: str, sid: str) -> dict[str, Any]:
    return next(s for s in _state(world, run_id)["steps"] if s["id"] == sid)


def _approve_g_req(world: World, run_id: str) -> None:
    appr = world.companion / f"runs/{run_id}/approvals.md"
    appr.write_text(
        appr.read_text().replace(
            "decision:          # approve | reject | changes | abort", "decision: approve"
        )
    )
    git(world.companion, "commit", "-qam", "approve G-req")
    git(world.companion, "push", "-q", "origin", "main")
    code, env = _cli(world, "gate", run_id, "approve", "--gate", "G-req", user="tl")
    assert code == 0, env
    world.sync_companion()
    code, env = _cli(world, "state", "resume", run_id)
    assert code == 0, env


# ------------------------------------------------------------------------------- retry (B)
def test_a_step_whose_attempt_never_finished_runs_again_as_a_new_attempt(world: World) -> None:
    # HMS-47: the session stopped in the middle of a step; nothing was decided.
    run_id = start_run(world)
    _, nxt = next_action(world, run_id)
    art = nxt["data"]["artifact_path"]
    (world.companion / art).parent.mkdir(parents=True, exist_ok=True)
    (world.companion / art).write_text("half written\n", encoding="utf-8")
    code, env = _cli(world, "state", "retry", run_id, "--step", "req", "--reason", "session closed")
    assert code == 0, env
    assert env["data"]["replaced_attempt"] == 1 and env["data"]["next_attempt"] == 2
    st = _step(world, run_id, "req")
    assert st["status"] == "READY" and st["budget_used"]["rework"] == 1
    rec = _state(world, run_id)["recoveries"]
    assert [(r["kind"], r["step"], r["attempt"], r["reason"]) for r in rec] == [
        ("retry", "req", 1, "session closed")
    ]
    _, nxt = next_action(world, run_id)
    assert nxt["data"]["attempt"] == 2 and nxt["data"]["cause"] == "manual_retry"
    assert nxt["data"]["feedback"] is None  # the same inputs, nothing new
    history = world.companion / art.replace("/req.md", "/history/req/a1/req.md")
    assert history.read_text(encoding="utf-8") == "half written\n"  # replaced, kept
    assert do_req_step(world, run_id)["code"] == 0  # and the step can finish now


def test_retry_refuses_a_step_that_was_decided_and_points_to_rewind(world: World) -> None:
    run_id = start_run(world)
    assert do_req_step(world, run_id)["code"] == 0
    _code, env = _cli(world, "state", "retry", run_id, "--step", "req", "--reason", "try again")
    assert env["code"] == "E-RUN-05", env
    assert "rewind" in json.dumps(env)


def test_retry_needs_a_reason_and_a_skill_step(world: World) -> None:
    run_id = start_run(world)
    next_action(world, run_id)
    _, env = _cli(world, "state", "retry", run_id, "--step", "req", "--reason", "  ")
    assert env["code"] == "E-USE-01", env
    _, env = _cli(world, "state", "retry", run_id, "--step", "G-req", "--reason", "x")
    assert env["code"] == "E-USE-01" and "not a skill step" in json.dumps(env), env


# ------------------------------------------------------------------------------ rewind (C)
def test_going_back_reruns_the_step_with_the_note_and_every_step_after_it(world: World) -> None:
    run_id = start_run(world)
    assert do_req_step(world, run_id)["code"] == 0
    next_action(world, run_id)  # pauses at G-req
    _approve_g_req(world, run_id)
    _, nxt = next_action(world, run_id)
    assert nxt["data"]["step"] == "split"  # split's attempt 1 is open
    note = "REQ-2 must keep the 24 hour retention"
    code, env = _cli(world, "state", "rewind", run_id, "--to", "req", "--note", note)
    assert code == 0, env
    assert env["data"]["rerun"] == ["split"] and env["data"]["withdrawn_gates"] == []
    assert _step(world, run_id, "req")["status"] == "READY"
    assert _step(world, run_id, "split")["status"] == "STALE"
    assert _step(world, run_id, "G-req")["status"] == "PENDING"  # approved again later
    state = _state(world, run_id)
    assert state["status"] == "RUNNING" and not state.get("cursor")
    rec = state["recoveries"][-1]
    assert rec["kind"] == "rewind" and rec["invalidated"] == ["split"]
    assert rec["note_sha256"] == approvals_md.comment_sha256(note)
    _, nxt = next_action(world, run_id)
    assert nxt["data"]["step"] == "req" and nxt["data"]["attempt"] == 2
    assert nxt["data"]["cause"] == "rewind"
    fb = json.loads((world.companion / nxt["data"]["feedback"]).read_text(encoding="utf-8"))
    assert fb["kind"] == "rework" and fb["comment"] == note
    assert fb["comment_sha256"] == rec["note_sha256"]


def test_going_back_from_an_escalation_withdraws_its_gate(world: World) -> None:
    run_id = start_run(world)
    res = do_req_step(world, run_id, score=2)
    assert res["env"]["data"]["action"] == "pause_approval"
    code, env = _cli(world, "state", "rewind", run_id, "--to", "req", "--note", "say what is new")
    assert code == 0, env
    assert env["data"]["withdrawn_gates"] == ["G-escalate-req-a1"]
    state = _state(world, run_id)
    gate = next(g for g in state["gates"] if g["id"] == "G-escalate-req-a1")
    assert gate["status"] == "WITHDRAWN" and state["status"] == "RUNNING"
    # nobody can sign the withdrawn gate any more
    _, env = _cli(world, "gate", run_id, "approve", "--gate", "G-escalate-req-a1", user="tl")
    assert env["code"] == "E-RUN-05", env
    _, nxt = next_action(world, run_id)
    assert nxt["data"]["cause"] == "rewind" and nxt["data"]["attempt"] == 2


def test_going_back_waits_for_a_workflow_gate_to_be_decided(world: World) -> None:
    run_id = start_run(world)
    assert do_req_step(world, run_id)["code"] == 0
    next_action(world, run_id)  # pauses at G-req
    _, env = _cli(world, "state", "rewind", run_id, "--to", "req", "--note", "redo")
    assert env["code"] == "E-RUN-05" and "changes or reject" in json.dumps(env), env


def test_recovery_stops_at_the_rework_limit(world: World) -> None:
    run_id = start_run(world)
    assert do_req_step(world, run_id)["code"] == 0
    for n in (1, 2):
        code, env = _cli(world, "state", "rewind", run_id, "--to", "req", "--note", f"try {n}")
        assert code == 0 and env["data"]["rework_used"] == n, env
    _, env = _cli(world, "state", "rewind", run_id, "--to", "req", "--note", "try 3")
    assert env["code"] == "E-RUN-05" and "rework limit" in json.dumps(env), env
    assert "tsl state cancel" in json.dumps(env)


# ------------------------------------------------------------------------- new run (A)
def test_a_held_lock_points_to_cancel(world: World) -> None:
    start_run(world)
    _code, env, _out, err = world.cli(
        ["state", "start", "brownfield-change", "ABC-142", "--json"], session=SESSION
    )
    assert env is not None and env["code"] == "E-LOCK-01", (env, err)
    run_id = env["data"]["run_id"]
    assert env["next"] == f"/truminds:resume {run_id}"  # still the one command to run
    assert env["data"]["cancel"] == f'tsl state cancel {run_id} --reason "..."'
    assert "to start again cancel it first" in env["message"]


# --------------------------------------------------------------------- review of #110 fixes
OTHER = "sess-0002"


def test_take_over_makes_this_session_the_holder(world: World) -> None:
    # The first session is still active; a second one takes the run over to retry the step,
    # and its next tsl call is not refused as another session's (E-RUN-11).
    run_id = start_run(world)
    next_action(world, run_id)
    args = ["state", "retry", run_id, "--step", "req", "--reason", "laptop changed", "--json"]
    code, env, _, _ = world.cli(args, session=OTHER)
    assert env is not None and env["code"] == "E-RUN-11", env
    code, env, _, err = world.cli([*args[:-1], "--take-over", "--json"], session=OTHER)
    assert code == 0, (env, err)
    assert _state(world, run_id)["active_session"]["session_id"] == OTHER
    code, nxt, _, err = world.cli(["next", run_id, "--json"], session=OTHER)
    assert code == 0 and nxt is not None and nxt["data"]["cause"] == "manual_retry", (nxt, err)


def test_a_later_attempt_keeps_its_own_cause(world: World) -> None:
    # The recovery names the attempt it replaced: attempt 3 after a review retry of attempt 2
    # is retry_review, never manual_retry again (the test clock never moves).
    run_id = start_run(world)
    next_action(world, run_id)
    _cli(world, "state", "retry", run_id, "--step", "req", "--reason", "session closed")
    major = {
        "id": "F-1",
        "severity": "major",
        "category": "completeness",
        "text": "Retention rule is not listed as a requirement",
        "cites": [
            {
                "ref": "context/intent-baseline.md#data-retention",
                "quote": "Order events are kept 24 hours",
            }
        ],
    }
    assert do_req_step(world, run_id, findings=[major])["code"] == 2  # attempt 2: RETRY
    _, nxt = next_action(world, run_id)
    assert nxt["data"]["attempt"] == 3 and nxt["data"]["cause"] == "retry_review"


def test_a_rewind_keeps_the_feedback_decide_wrote(world: World) -> None:
    run_id = start_run(world)
    major = {
        "id": "F-1",
        "severity": "major",
        "category": "completeness",
        "text": "Retention rule is not listed as a requirement",
        "cites": [
            {
                "ref": "context/intent-baseline.md#data-retention",
                "quote": "Order events are kept 24 hours",
            }
        ],
    }
    assert do_req_step(world, run_id, findings=[major])["code"] == 2  # attempt 1: RETRY
    code, env = _cli(world, "state", "rewind", run_id, "--to", "req", "--note", "keep 24 h")
    assert code == 0, env
    fb = json.loads(
        (world.companion / f"runs/{run_id}/feedback/req.a1.json").read_text(encoding="utf-8")
    )
    assert fb["must_resolve"] == ["F-1"] and fb["comment"] == "keep 24 h"


def test_a_signed_escalation_is_never_withdrawn(world: World) -> None:
    run_id = start_run(world)
    do_req_step(world, run_id, score=2)  # escalates
    appr = world.companion / f"runs/{run_id}/approvals.md"
    appr.write_text(
        appr.read_text().replace(
            "decision:          # approve | reject | changes | abort", "decision: approve"
        )
    )
    git(world.companion, "commit", "-qam", "decision")
    git(world.companion, "push", "-q", "origin", "main")
    code, env = _cli(world, "gate", run_id, "approve", "--gate", "G-escalate-req-a1", user="tl")
    assert code == 0, env
    world.sync_companion()
    _, env = _cli(world, "state", "rewind", run_id, "--to", "req", "--note", "redo")
    assert env["code"] == "E-RUN-05" and "is signed" in json.dumps(env), env
    assert "tsl state resume" in json.dumps(env)


def test_only_a_decided_attempt_is_a_starting_point() -> None:
    from types import SimpleNamespace

    from tsl.orchestrator.loop import _Loop

    attempts = [{"n": 1, "outcome": None}, {"n": 2, "outcome": "PASS"}]
    ctx = SimpleNamespace(step=lambda sid: {"attempts": attempts})
    loop = _Loop.__new__(_Loop)
    assert not loop._seeded(ctx, "req", 2, "rewind")  # type: ignore[arg-type]
    assert loop._seeded(ctx, "req", 3, "rewind")  # type: ignore[arg-type]
    assert loop._seeded(ctx, "req", 2, "retry_checks")  # type: ignore[arg-type]
    assert not loop._seeded(ctx, "req", 2, "manual_retry")  # type: ignore[arg-type]
