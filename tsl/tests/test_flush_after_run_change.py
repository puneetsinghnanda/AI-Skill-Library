"""Run status reaches the portal right away: run-changing commands send queued events (best effort)."""

from __future__ import annotations

from typing import Any

import pytest

from e2e_steps import SESSION, start_run
from helpers import World
from test_next_code_loop import _nxt, _review, _start, _to_reviewer
from tsl.insights.client import HttpInsightsClient, HttpResult, InsightsUnavailable
from tsl.telemetry import emit as emit_mod
from tsl.telemetry.emit import send_soon


def test_state_start_sends_run_started_without_waiting_for_session_end(world: World) -> None:
    run_id = start_run(world)
    sent = [e for e in world.insights.events if e.get("type") == "run.started"]
    assert [e.get("run_id") for e in sent] == [run_id]
    assert world.rt().outbox().stats()["pending"] == 0


def test_cancel_sends_the_status_change(world: World) -> None:
    run_id = start_run(world)
    code, env, _, err = world.cli(
        ["state", "cancel", run_id, "--reason", "test", "--json"], session=SESSION
    )
    assert code == 0, (env, err)
    changed = [e for e in world.insights.events if e.get("type") == "run.status_changed"]
    assert changed and changed[-1]["body"]["to"] == "COMPLETED"


def test_event_service_failure_never_fails_the_command(world: World) -> None:
    world.insights.event_responses = [HttpResult(503, None)] * 5
    run_id = start_run(world)
    assert run_id
    assert world.rt().outbox().stats()["pending"] >= 1


def test_state_start_itself_sends_run_started(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Turn off the CLI's after-command send so only start()'s own flush can deliver the event.
    monkeypatch.setattr("tsl.telemetry.emit.send_soon", lambda get_rt: None)
    run_id = start_run(world)
    sent = [e for e in world.insights.events if e.get("type") == "run.started"]
    assert [e.get("run_id") for e in sent] == [run_id]


def test_state_start_succeeds_while_the_event_service_is_offline(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Start itself needs Insights (identity); only event delivery is down here.
    def offline(token: str, events: list[dict[str, Any]]) -> HttpResult:
        raise InsightsUnavailable("offline")

    monkeypatch.setattr(world.insights, "post_events", offline)
    assert start_run(world)
    assert world.rt().outbox().stats()["pending"] >= 1


def test_state_start_succeeds_when_the_flush_itself_raises(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(rt: object, max_seconds: float) -> None:
        raise RuntimeError("token cache corrupt")

    monkeypatch.setattr("tsl.telemetry.emit.flush", broken)
    assert start_run(world)
    assert world.rt().outbox().stats()["pending"] >= 1


# #117: a code-mode run advances through `tsl next` only, so next must send its step events.
def _sent(world: World, type_: str, run_id: str) -> list[dict[str, Any]]:
    return [
        e for e in world.insights.events if e.get("type") == type_ and e.get("run_id") == run_id
    ]


def test_next_sends_step_started_without_waiting_for_session_end(world: World) -> None:
    run_id = _start(world)
    d = _nxt(world, run_id)
    assert d["action"] == "run_step"
    assert [e["body"]["step"] for e in _sent(world, "step.started", run_id)] == ["req"]
    assert world.rt().outbox().stats()["pending"] == 0


def test_next_sends_step_decided_when_it_decides(world: World) -> None:
    run_id = _start(world)
    _review(world, _to_reviewer(world, run_id))
    assert _nxt(world, run_id)["action"] == "pause_approval"
    assert [e["body"]["step"] for e in _sent(world, "step.decided", run_id)] == ["req"]
    assert world.rt().outbox().stats()["pending"] == 0


def test_next_succeeds_while_the_event_service_fails(world: World) -> None:
    run_id = _start(world)
    world.insights.event_responses = [HttpResult(503, None)] * 5
    assert _nxt(world, run_id)["action"] == "run_step"
    assert not _sent(world, "step.started", run_id)
    assert world.rt().outbox().stats()["pending"] >= 1


# Review of #117: the send after a run-changing command must stay cheap.
def _held_for_sign_in(world: World) -> None:
    box = world.rt().outbox()
    box.enqueue("hook.decision", {"hook": "pre-tool", "decision": "allow", "code": None})
    box.flush(lambda force: "t", lambda t, e: HttpResult(401, None), 5)
    assert box.stats()["auth_blocked"] == 1


def _count_posts(world: World, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    posts: list[int] = []
    real = world.insights.post_events

    def post(token: str, events: list[dict[str, Any]]) -> HttpResult:
        posts.append(len(events))
        return real(token, events)

    monkeypatch.setattr(world.insights, "post_events", post)
    return posts


def test_send_soon_skips_when_only_events_held_for_sign_in_wait(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    _held_for_sign_in(world)
    posts = _count_posts(world, monkeypatch)
    send_soon(world.rt)
    assert posts == []
    assert world.rt().outbox().stats()["pending"] == 1


def test_send_soon_takes_held_events_along_with_a_new_one(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    _held_for_sign_in(world)
    posts = _count_posts(world, monkeypatch)
    world.rt().outbox().enqueue(
        "hook.decision", {"hook": "pre-tool", "decision": "allow", "code": None}
    )
    send_soon(world.rt)
    assert posts == [2] and world.rt().outbox().stats()["pending"] == 0


def test_quick_send_never_refreshes_the_token(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    rt = world.rt()
    rt.outbox().enqueue("hook.decision", {"hook": "pre-tool", "decision": "allow", "code": None})
    forced: list[bool] = []
    real = rt.identity().silent_token

    def silent_token(force_refresh: bool = False) -> str:
        forced.append(force_refresh)
        return real(force_refresh=force_refresh)

    monkeypatch.setattr(rt.identity(), "silent_token", silent_token)
    world.insights.event_responses = [HttpResult(401, None)] * 3
    res = emit_mod.flush(rt, 2.0, quick=True)
    assert forced == [False] and res.auth_failed
    assert rt.outbox().stats()["auth_blocked"] == 1


def test_quick_send_posts_with_a_short_timeout(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    rt = world.rt()
    rt.outbox().enqueue("hook.decision", {"hook": "pre-tool", "decision": "allow", "code": None})
    timeouts: list[float] = []

    def post(self: HttpInsightsClient, token: str, events: list[dict[str, Any]]) -> HttpResult:
        timeouts.append(self.timeout)
        return HttpResult(202, {"accepted": len(events), "duplicates": [], "rejected": []})

    monkeypatch.setattr(HttpInsightsClient, "post_events", post)
    monkeypatch.setattr(rt, "insights", HttpInsightsClient("http://insights.invalid", 5.0))
    emit_mod.flush(rt, 2.0, quick=True)
    assert timeouts == [emit_mod.QUICK_POST_SECONDS]
