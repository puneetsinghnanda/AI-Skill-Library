"""Parallel forked steps (tsl next --all) and the default driver (the mod's session marker)."""

from __future__ import annotations

import json
import threading
from typing import Any

from e2e_steps import SESSION
from helpers import World
from tsl.core.clock import iso
from tsl.core.repo import Companion
from tsl.schemas.registry import errors
from tsl.state.store import RunStore, close_decided, latest

# The fixture's brownfield-change, reshaped: split and impl both after req, the PR after both
# (as ut and secrev after impl in brownfield-small).
PARALLEL_STEPS = """steps:
  - id: req
    skill: requirement-review@^1.0
    inputs: {ticket: run.ticket, baseline: context.intent-baseline}
  - id: split
    skill: story-split@^1.0
    after: [req]
    inputs: {intent: req.intent}
  - id: impl
    skill: implement@^1.0
    after: [req]
    inputs: {ticket: run.ticket}
  - pr: true
    after: [split, impl]
"""


def _parallel_workflow(w: World) -> None:
    wf = w.plugin / "workflows" / "brownfield-change.workflow.yaml"
    text = wf.read_text(encoding="utf-8")
    wf.write_text(text[: text.index("steps:\n")] + PARALLEL_STEPS, encoding="utf-8")


def _start(w: World, *extra: str, ticket: str = "ABC-142", session: str | None = SESSION) -> Any:
    code, env, _, err = w.cli(
        ["state", "start", "brownfield-change", ticket, "--loop", "code", *extra, "--json"],
        session=session,
    )
    assert code == 0 and env is not None, (env, err)
    return env["data"]


def _state(w: World, run_id: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(
        (w.companion / f"runs/{run_id}/state.json").read_text(encoding="utf-8")
    )
    return data


def _update(w: World, run_id: str, fn: Any) -> dict[str, Any]:
    with w.using("eng", SESSION) as rt:
        return RunStore(rt, Companion(w.companion), run_id).update(fn)


def _req_done(w: World) -> str:
    """A mod-driven run (every step forked) whose req has passed."""
    _parallel_workflow(w)
    run_id = str(_start(w, "--driver", "mod")["run_id"])

    def done(st: dict[str, Any]) -> None:
        next(s for s in st["steps"] if s["id"] == "req")["status"] = "DONE"

    _update(w, run_id, done)
    return run_id


def _next(w: World, run_id: str, *extra: str) -> dict[str, Any]:
    code, env, _, err = w.cli(["next", run_id, *extra, "--json"], session=SESSION)
    assert code == 0 and env is not None, (env, err)
    return dict(env["data"])


def _decided(w: World, run_id: str, step: str) -> None:
    """What tsl decide leaves for a passed step: its attempt decided, the step closed."""

    def apply(st: dict[str, Any]) -> None:
        s = next(x for x in st["steps"] if x["id"] == step)
        a = latest(s)
        assert a is not None
        a["outcome"], a["decided_at"] = "PASS", iso(w.clock())
        s["status"] = "DONE"
        close_decided(st, step)

    _update(w, run_id, apply)


def _v1(w: World, run_id: str) -> dict[str, Any]:
    from tsl.orchestrator.next import next_action

    with w.using("eng", SESSION) as rt:
        data, _ = next_action(rt, Companion(w.companion), run_id)
    return data


def test_all_opens_both_forked_steps_after_their_common_step(world: World) -> None:
    run_id = _req_done(world)
    d = _next(world, run_id, "--all")
    assert d["action"] == "batch" and errors("next-action.v2", d) == [], d
    acts = {a["step"]: a for a in d["actions"]}
    assert set(acts) == {"split", "impl"}
    assert all(a["action"] == "run_step" and a["runner"]["mode"] == "fork" for a in acts.values())
    st = _state(world, run_id)
    assert errors("run-state.v1", st) == []
    assert [c["step"] for c in st["cursors"]] == ["split", "impl"]
    assert st["cursor"] == st["cursors"][0]
    again = _next(world, run_id, "--all")  # nothing changed: the same steps, none opened twice
    assert {a["step"] for a in again["actions"]} == {"split", "impl"}
    assert all(a["attempt"] == 1 for a in again["actions"])


def test_single_form_is_unchanged(world: World) -> None:
    run_id = _req_done(world)
    _update(world, run_id, lambda st: st.update(driver="skill"))
    d = _next(world, run_id)
    assert d["action"] == "run_step" and d["step"] == "split" and "actions" not in d
    st = _state(world, run_id)
    assert "cursors" not in st and st["cursor"] == {"step": "split", "attempt": 1}
    assert _next(world, run_id)["step"] == "split"


def test_decide_on_one_leaves_the_other_open_and_pr_waits_for_both(world: World) -> None:
    run_id = _req_done(world)
    _next(world, run_id, "--all")
    _decided(world, run_id, "split")
    st = _state(world, run_id)
    assert "cursors" not in st and st["cursor"] == {"step": "impl", "attempt": 1}
    d = _next(world, run_id, "--all")
    assert [(a["step"], a["action"]) for a in d["actions"]] == [("impl", "run_step")]
    assert _v1(world, run_id)["action"] == "run_skill"  # the PR is not opened yet
    _decided(world, run_id, "impl")
    assert _state(world, run_id)["cursor"] is None
    assert _v1(world, run_id)["action"] == "open_pr"


def test_decide_refuses_a_step_that_is_not_open(world: World) -> None:
    run_id = _req_done(world)
    _next(world, run_id, "--all")
    st = _state(world, run_id)
    art = str(latest(next(s for s in st["steps"] if s["id"] == "split"))["artifact"])  # type: ignore[index]
    _decided(world, run_id, "split")
    (world.companion / art).parent.mkdir(parents=True, exist_ok=True)
    (world.companion / art).write_text("x", encoding="utf-8")
    code, env, _, _ = world.cli(["decide", art, "--json"], session=SESSION)
    assert code != 0 and env is not None and env["code"] == "E-RUN-09"


def test_concurrent_store_updates_lose_nothing(world: World, monkeypatch: Any) -> None:
    from tsl.state import store

    # Correctness, not timing: under a loaded test machine a waiter may wait past 60 s.
    monkeypatch.setattr(store, "LOCAL_WAIT_S", 600.0)
    run_id = str(_start(world)["run_id"])
    rev0 = int(_state(world, run_id)["rev"])
    rt = world.rt("eng", SESSION)
    failures: list[BaseException] = []

    def worker() -> None:
        store = RunStore(rt, Companion(world.companion), run_id)
        try:
            for _ in range(5):
                store.update(lambda st: None)
        except BaseException as exc:  # reported below
            failures.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert failures == [], [repr(f) for f in failures]
    assert int(_state(world, run_id)["rev"]) == rev0 + 10


def test_skill_driver_is_the_default_and_mod_is_opt_in(world: World) -> None:
    rt = world.rt("eng", SESSION)
    rt.env = {k: v for k, v in rt.env.items() if k != "TSL_DRIVER"}
    assert _start(world, ticket="ABC-201")["driver"] == "skill"
    rt.env = {**rt.env, "TSL_DRIVER": "mod"}
    data = _start(world, ticket="ABC-202")
    assert data["driver"] == "mod" and data["step_runners"]
    assert _start(world, "--driver", "skill", ticket="ABC-203")["driver"] == "skill"


def test_one_driver_at_a_time(world: World) -> None:
    run_id = _req_done(world)
    _next(world, run_id, "--all")  # the mod's call opens split and impl
    before = _state(world, run_id)
    d = _next(world, run_id)  # the session while the mod drives
    assert d["action"] == "wait" and errors("next-action.v2", d) == []
    assert _state(world, run_id)["current_action"] == before["current_action"]
    taken = _next(world, run_id, "--take-over")
    assert taken["action"] == "run_step" and _state(world, run_id)["driver"] == "skill"
    assert _next(world, run_id, "--all")["action"] == "wait"  # the mod stands down


def test_hook_calls_count_for_the_step_they_name(tmp_path: Any) -> None:
    from tsl.hooks.dispatch import Ctx, call_step

    a = "artifacts/ABC-1/run_x/{}.md"
    st = {
        "cursor": {"step": "ut", "attempt": 1},
        "cursors": [{"step": "ut", "attempt": 1}, {"step": "secrev", "attempt": 2}],
        "steps": [
            {"id": s, "attempts": [{"n": n, "artifact": a.format(s)}]}
            for s, n in (("ut", 1), ("secrev", 2))
        ],
    }
    idx = {"_state": st, "companion": str(tmp_path), "run_id": "run_x"}

    def ctx(tool_input: dict[str, Any], agent: str = "") -> Ctx:
        data = {"session_id": "s1", "tool_input": tool_input, "agent_id": agent}
        return Ctx("pre-tool", data, {}, tmp_path, lambda: None)

    sec = {"step": "secrev", "attempt": 2}
    win = "C:\\c\\" + a.format("secrev").replace("/", "\\")
    assert call_step(idx, ctx({"file_path": win}, "ag1")) == sec
    assert call_step(idx, ctx({"command": "npm test"}, "ag1")) == sec  # remembered by agent
    assert call_step(idx, ctx({"command": "npm test"}, "ag2")) == {}  # unknown: no step
    rel = "runs/run_x/review-input/ut.review.json"
    assert call_step(idx, ctx({"file_path": rel}))["step"] == "ut"
    one = {**st, "cursors": None}
    assert call_step({**idx, "_state": one}, ctx({}))["step"] == "ut"  # one step: as before
