"""Local outbox and `tsl events flush` (SDD-04 §8, SDD-08 POST /v1/events)."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from helpers import START, World
from tsl.core.clock import FrozenClock
from tsl.core.errors import TslError
from tsl.core.ids import IdFactory
from tsl.insights.client import HttpResult, InsightsUnavailable
from tsl.telemetry import outbox as outbox_mod
from tsl.telemetry.outbox import MAX_BACKOFF, Outbox

BODY = {"hook": "pre-tool", "decision": "allow", "code": None}


@pytest.fixture
def box(tmp_path: Path) -> Outbox:
    clock = FrozenClock(START)
    return Outbox(tmp_path / "outbox.db", clock, IdFactory(clock, seed=1), strict=True)


def _fill(box: Outbox, n: int) -> list[str]:
    return [str(box.enqueue("hook.decision", dict(BODY))) for _ in range(n)]


def _tok(force: bool) -> str:
    return "tok"


def test_enqueue_validates(box: Outbox, tmp_path: Path) -> None:
    with pytest.raises(TslError) as e:
        box.enqueue("hook.decision", {"hook": "pre-tool"})
    assert e.value.code == "E-INT-01"
    lenient = Outbox(tmp_path / "o2.db", box.clock, box.ids, strict=False)
    assert lenient.enqueue("no.such.type", {}) is None
    assert lenient.stats()["pending"] == 0


def test_schema_and_wal(box: Outbox) -> None:
    _fill(box, 1)
    c = sqlite3.connect(box.path)
    assert c.execute("PRAGMA user_version").fetchone()[0] == 1
    assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_flush_accepted_duplicates_rejected(box: Outbox) -> None:
    ids = _fill(box, 3)
    sent: list[list[dict[str, Any]]] = []

    def post(tok: str, events: list[dict[str, Any]]) -> HttpResult:
        sent.append(events)
        return HttpResult(
            202,
            {
                "accepted": 1,
                "duplicates": [ids[1]],
                "rejected": [{"event_id": ids[2], "code": "E-ING-03"}],
            },
        )

    res = box.flush(_tok, post, 5)
    assert (res.sent, res.duplicates, res.rejected, res.pending, res.dead) == (1, 1, 1, 0, 1)
    assert {e["event_id"] for e in sent[0]} == set(ids)
    dead = box.events("dead")[0]
    assert dead["event_id"] == ids[2]


def test_unknown_schema_version_stays_queued(box: Outbox) -> None:
    # SDD-08 §4.3: E-ING-02 is "keep queued; upgrade tsl"; every other E-ING code is dead
    ids = _fill(box, 2)

    def post(tok: str, events: list[dict[str, Any]]) -> HttpResult:
        return HttpResult(
            202,
            {
                "duplicates": [],
                "rejected": [
                    {"event_id": ids[0], "code": "E-ING-02"},
                    {"event_id": ids[1], "code": "E-ING-01"},
                ],
            },
        )

    res = box.flush(_tok, post, 5)
    assert (res.rejected, res.pending, res.dead) == (2, 1, 1)
    pending = box.events("pending")
    assert [e["event_id"] for e in pending] == [ids[0]]
    c = sqlite3.connect(box.path)
    assert c.execute("SELECT last_error FROM event WHERE event_id=?", (ids[0],)).fetchone() == (
        "E-ING-02",
    )
    c.close()
    assert [e["event_id"] for e in box.events("dead")] == [ids[1]]
    # a later flush against a newer service sends it
    box.clock.advance(seconds=MAX_BACKOFF + 1)  # type: ignore[attr-defined]
    res = box.flush(_tok, lambda t, e: HttpResult(202, {"duplicates": [], "rejected": []}), 5)
    assert (res.sent, res.pending, res.dead) == (1, 0, 1)


def test_offline_keeps_events(box: Outbox) -> None:
    _fill(box, 2)

    def down(tok: str, events: list[dict[str, Any]]) -> HttpResult:
        raise InsightsUnavailable("x")

    res = box.flush(_tok, down, 5)
    assert res.offline and res.pending == 2 and res.sent == 0
    # backoff: not due again immediately
    called: list[int] = []
    box.flush(_tok, lambda t, e: called.append(1) or HttpResult(202, {}), 5)  # type: ignore[func-returns-value]
    assert called == []
    box.clock.advance(seconds=10)  # type: ignore[attr-defined]
    res = box.flush(_tok, lambda t, e: HttpResult(202, {"duplicates": [], "rejected": []}), 5)
    assert res.sent == 2 and res.pending == 0


def test_429_and_5xx_back_off(box: Outbox) -> None:
    _fill(box, 1)
    res = box.flush(_tok, lambda t, e: HttpResult(429, None, {"Retry-After": "120"}), 5)
    assert res.pending == 1
    box.clock.advance(seconds=60)  # type: ignore[attr-defined]
    called: list[int] = []
    box.flush(_tok, lambda t, e: called.append(1) or HttpResult(503, None), 5)  # type: ignore[func-returns-value]
    assert called == []
    box.clock.advance(seconds=61)  # type: ignore[attr-defined]
    res = box.flush(_tok, lambda t, e: HttpResult(503, None), 5)
    attempts = sqlite3.connect(box.path).execute("SELECT attempts FROM event").fetchone()[0]
    assert res.pending == 1 and attempts == 2


def test_413_splits_batch(box: Outbox) -> None:
    _fill(box, 4)
    sizes: list[int] = []

    def post(tok: str, events: list[dict[str, Any]]) -> HttpResult:
        sizes.append(len(events))
        if len(events) > 1:
            return HttpResult(413, None)
        return HttpResult(202, {"duplicates": [], "rejected": []})

    res = box.flush(_tok, post, 5)
    assert res.sent == 4 and sizes[0] == 4 and sizes.count(1) == 4


def test_401_refreshes_once_then_auth_error(box: Outbox) -> None:
    _fill(box, 1)
    forced: list[bool] = []

    def tok(force: bool) -> str:
        forced.append(force)
        return "t2" if force else "t1"

    res = box.flush(
        tok, lambda t, e: HttpResult(202, {}) if t == "t2" else HttpResult(401, None), 5
    )
    assert forced == [False, True] and res.sent == 1
    _fill(box, 1)
    res = box.flush(tok, lambda t, e: HttpResult(401, None), 5)
    assert res.auth_failed and res.pending == 1

    def no_token(force: bool) -> str:
        raise TslError("E-AUTH-01")

    res = box.flush(no_token, lambda t, e: HttpResult(202, {}), 5)
    assert res.auth_failed and res.pending == 1


def test_auth_failure_marks_events_auth_without_counting_attempts(box: Outbox) -> None:
    """#117: an event held back by auth says why, and a login sends it at once (no back-off)."""
    _fill(box, 2)

    def no_token(force: bool) -> str:
        raise TslError("E-AUTH-01")

    for tok in (no_token, lambda force: "t"):  # no token, then a token the service refuses
        box.flush(tok, lambda t, e: HttpResult(401, None), 5)
        rows = (
            sqlite3.connect(box.path)
            .execute("SELECT status, attempts, last_error FROM event")
            .fetchall()
        )
        assert rows == [("pending", 0, "AUTH")] * 2
        assert box.stats()["auth_blocked"] == 2
    res = box.flush(_tok, lambda t, e: HttpResult(202, {}), 5)
    assert res.sent == 2 and box.stats()["auth_blocked"] == 0


def _rows(box: Outbox) -> list[tuple[Any, ...]]:
    return (
        sqlite3.connect(box.path)
        .execute("SELECT status, attempts, last_error FROM event ORDER BY rowid")
        .fetchall()
    )


def _hold_for_sign_in(box: Outbox) -> None:
    box.flush(lambda force: "t", lambda t, e: HttpResult(401, None), 5)
    assert box.stats()["auth_blocked"] == box.stats()["pending"]


@pytest.mark.parametrize("on_refresh", [False, True])
def test_unreachable_sign_in_provider_is_a_network_failure(box: Outbox, on_refresh: bool) -> None:
    """E-NET-02 from the token: back off as offline, never 'waiting on login'."""
    _fill(box, 1)

    def tok(force: bool) -> str:
        if force or not on_refresh:
            raise TslError("E-NET-02")
        return "t"

    res = box.flush(tok, lambda t, e: HttpResult(401, None), 5)
    assert res.offline and not res.auth_failed
    assert _rows(box) == [("pending", 1, "NET")]
    assert box.stats()["auth_blocked"] == 0 and box.due() == 0


def test_flush_without_refresh_holds_a_401_for_sign_in(box: Outbox) -> None:
    _fill(box, 1)
    forced: list[bool] = []

    def tok(force: bool) -> str:
        forced.append(force)
        return "t"

    res = box.flush(tok, lambda t, e: HttpResult(401, None), 5, refresh=False)
    assert forced == [False] and res.auth_failed
    assert _rows(box) == [("pending", 0, "AUTH")]


def test_due_leaves_out_events_held_for_sign_in_and_backing_off(box: Outbox) -> None:
    _fill(box, 2)
    _hold_for_sign_in(box)
    assert box.due() == 0
    _fill(box, 1)
    assert box.due() == 1
    box.flush(_tok, lambda t, e: HttpResult(503, None), 5)  # all three back off
    assert box.due() == 0


def test_a_token_the_service_takes_clears_marks_of_events_left_unsent(box: Outbox) -> None:
    """The 413 split's second half is never sent when the first half fails: it must not keep
    saying 'waiting on login' once the service has taken the token."""
    _fill(box, 4)
    _hold_for_sign_in(box)

    def post(tok: str, events: list[dict[str, Any]]) -> HttpResult:
        return HttpResult(413, None) if len(events) > 2 else HttpResult(503, None)

    box.flush(_tok, post, 5)
    assert box.stats()["auth_blocked"] == 0
    assert [r[2] for r in _rows(box)] == ["HTTP-503", "HTTP-503", None, None]


def test_events_past_the_deadline_lose_the_mark_too(
    box: Outbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fill(box, 3)
    _hold_for_sign_in(box)
    monkeypatch.setattr(outbox_mod, "BATCH", 1)
    clock = iter([0.0, 0.0, 99.0, 99.0])
    monkeypatch.setattr(time, "monotonic", lambda: next(clock, 99.0))
    res = box.flush(_tok, lambda t, e: HttpResult(202, {}), 1)
    assert res.sent == 1 and box.stats()["pending"] == 2
    assert box.stats()["auth_blocked"] == 0


def test_lease_expiry_recovers_crashed_sender(box: Outbox) -> None:
    _fill(box, 1)
    c = sqlite3.connect(box.path)
    lease = "2026-01-01T00:01:00Z"
    c.execute("UPDATE event SET status='sending', lease_until=?", (lease,))
    c.commit()
    ok = lambda t, e: HttpResult(202, {"duplicates": [], "rejected": []})  # noqa: E731
    assert box.flush(_tok, ok, 5).sent == 0
    box.clock.advance(seconds=61)  # type: ignore[attr-defined]
    assert box.flush(_tok, ok, 5).sent == 1


def test_never_drops_pending_and_housekeeps_sent(box: Outbox) -> None:
    _fill(box, 2)
    box.flush(_tok, lambda t, e: HttpResult(202, {"duplicates": [], "rejected": []}), 5)
    _fill(box, 1)
    box.clock.advance(days=30)  # type: ignore[attr-defined]
    box.flush(_tok, lambda t, e: (_ for _ in ()).throw(InsightsUnavailable("x")), 5)
    s = box.stats()
    assert s["pending"] == 1 and s["sent"] == 0


def test_retry_dead(box: Outbox) -> None:
    ids = _fill(box, 1)
    box.flush(
        _tok, lambda t, e: HttpResult(202, {"rejected": [{"event_id": ids[0], "code": "E"}]}), 5
    )
    assert box.stats()["dead"] == 1
    assert box.retry_dead() == 1 and box.stats()["pending"] == 1


def test_concurrent_writers(tmp_path: Path) -> None:
    db = tmp_path / "outbox.db"
    script = (
        "import sys\n"
        "from datetime import UTC, datetime\n"
        "from pathlib import Path\n"
        "from tsl.core.clock import FrozenClock\n"
        "from tsl.core.ids import IdFactory\n"
        "from tsl.telemetry.outbox import MAX_BACKOFF, Outbox\n"
        "c = FrozenClock(datetime(2026, 1, 1, tzinfo=UTC))\n"
        "b = Outbox(Path(sys.argv[1]), c, IdFactory(c, seed=int(sys.argv[2])), strict=True, lock_wait_s=30)\n"
        "for _ in range(25):\n"
        "    b.enqueue('hook.decision', {'hook': 'pre-tool', 'decision': 'allow', 'code': None})\n"
    )
    procs = [subprocess.Popen([sys.executable, "-c", script, str(db), str(i)]) for i in range(4)]
    assert [p.wait(timeout=60) for p in procs] == [0, 0, 0, 0]
    clock = FrozenClock(START)
    assert Outbox(db, clock, IdFactory(clock)).stats()["pending"] == 100


def _version(db: Path) -> int:
    c = sqlite3.connect(str(db))
    try:
        return int(c.execute("PRAGMA user_version").fetchone()[0])
    finally:
        c.close()


def test_new_file_gets_the_current_layout_and_wal(box: Outbox) -> None:
    box.enqueue("hook.decision", dict(BODY))
    assert _version(box.path) == outbox_mod.SCHEMA_VERSION
    c = sqlite3.connect(str(box.path))
    try:
        assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        c.close()


def test_existing_file_gets_later_layout_steps(
    box: Outbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    box.enqueue("hook.decision", dict(BODY))  # a file at version 1, as on engineers' laptops
    step2 = "ALTER TABLE event ADD COLUMN note TEXT;"
    monkeypatch.setattr(outbox_mod, "MIGRATIONS", {**outbox_mod.MIGRATIONS, 2: step2})
    monkeypatch.setattr(outbox_mod, "SCHEMA_VERSION", 2)
    assert box.stats()["pending"] == 1  # opening the file runs step 2 once
    assert _version(box.path) == 2
    c = sqlite3.connect(str(box.path))
    try:
        cols = {r[1] for r in c.execute("PRAGMA table_info(event)")}
    finally:
        c.close()
    assert "note" in cols
    box.stats()  # and not again: ALTER TABLE would fail on a second run


def test_a_layout_step_runs_once_when_two_processes_open_an_old_file(
    box: Outbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    box.enqueue("hook.decision", dict(BODY))
    step2 = "ALTER TABLE event ADD COLUMN note TEXT"
    monkeypatch.setattr(outbox_mod, "MIGRATIONS", {**outbox_mod.MIGRATIONS, 2: step2})
    monkeypatch.setattr(outbox_mod, "SCHEMA_VERSION", 2)
    first = box._conn()  # upgrades to 2
    try:
        # a second process that read version 1 before the upgrade: its step finds 2 and skips
        late = sqlite3.connect(str(box.path), isolation_level=None)
        try:
            box._upgrade(late, 2)  # would fail with "duplicate column" if it ran ALTER again
        finally:
            late.close()
    finally:
        first.close()
    assert _version(box.path) == 2


def test_setup_lock_wait_is_bounded(tmp_path: Path) -> None:
    db = tmp_path / "outbox.db"
    holder = sqlite3.connect(str(db), isolation_level=None)
    holder.execute("BEGIN EXCLUSIVE")  # another process mid-write on a brand-new file
    try:
        clock = FrozenClock(START)
        quick = Outbox(db, clock, IdFactory(clock), lock_wait_s=0.3)
        t0 = time.monotonic()
        with pytest.raises(sqlite3.OperationalError):
            quick.stats()
        assert time.monotonic() - t0 < 2.0
    finally:
        holder.execute("ROLLBACK")
        holder.close()


# ------------------------------------------------------------------------- CLI
def test_events_flush_command(world: World) -> None:
    rt = world.rt()
    rt.outbox().enqueue("hook.decision", dict(BODY))
    code, env, _, _ = world.cli(["events", "flush", "--json"])
    assert (
        code == 0 and env is not None and env["data"]["sent"] >= 1 and env["data"]["pending"] == 0
    )
    assert any(e["type"] == "hook.decision" for e in world.insights.events)
    assert all(
        set(e) >= {"event_id", "type", "schema_version", "occurred_at", "body"}
        for e in world.insights.events
    )


def test_events_flush_offline_is_a_warning(world: World) -> None:
    world.rt().outbox().enqueue("hook.decision", dict(BODY))
    world.insights.offline = True
    code, env, _, _ = world.cli(["events", "flush", "--json"])
    assert code == 0 and env is not None
    assert env["warnings"][0]["code"] == "E-NET-01" and env["data"]["pending"] >= 1


def test_events_flush_logged_out(world: World) -> None:
    world.rt().outbox().enqueue("hook.decision", dict(BODY))
    world.identities["eng"].logged_in = False
    code, env, _, _ = world.cli(["events", "flush", "--json"])
    assert code == 10 and env is not None and env["code"] == "E-AUTH-01"
    assert env["data"]["pending"] >= 1


def test_events_flush_retry_dead(world: World) -> None:
    box = world.rt().outbox()
    eid = box.enqueue("hook.decision", dict(BODY))
    world.insights.event_responses.append(
        HttpResult(202, {"duplicates": [], "rejected": [{"event_id": eid, "code": "E-ING-01"}]})
    )
    code, env, _, _ = world.cli(["events", "flush", "--json"])
    assert env is not None and env["data"]["dead"] >= 1
    code, env, _, _ = world.cli(["events", "flush", "--retry-dead", "--json"])
    assert code == 0 and env is not None and env["data"]["dead"] == 0
    assert json.dumps(world.insights.events).count(str(eid)) == 1
