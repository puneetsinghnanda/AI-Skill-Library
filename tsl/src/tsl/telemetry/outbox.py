"""Local SQLite outbox and flush (SDD-04 §8, Doc 5 R-04). Events are metadata only (NFR-10)."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from tsl.core.clock import Clock, iso, parse_iso
from tsl.core.errors import TslError
from tsl.core.ids import IdFactory
from tsl.insights.client import HttpResult, InsightsUnavailable

# Layout of the outbox file. Each step upgrades a file from the version before it; `_conn` runs
# the missing steps in order and records the version after each one, so an existing file gets
# every later step. To change the layout: add step N+1 here; SCHEMA_VERSION follows. A step runs
# in one transaction together with its version stamp, after re-reading the version under the
# write lock, so it runs exactly once even when several processes open an old file together.
# Steps are plain statements separated by ";" (no PRAGMA that cannot run in a transaction).
DDL = """
CREATE TABLE IF NOT EXISTS event (
  event_id        TEXT PRIMARY KEY,
  type            TEXT NOT NULL,
  schema_version  INTEGER NOT NULL,
  run_id          TEXT,
  occurred_at     TEXT NOT NULL,
  body            TEXT NOT NULL,
  status          TEXT NOT NULL CHECK (status IN ('pending','sending','sent','dead')),
  attempts        INTEGER NOT NULL DEFAULT 0,
  next_attempt_at TEXT NOT NULL,
  lease_until     TEXT,
  last_error      TEXT,
  created_at      TEXT NOT NULL,
  sent_at         TEXT
);
CREATE INDEX IF NOT EXISTS event_due ON event (status, next_attempt_at);
"""
MIGRATIONS: dict[int, str] = {1: DDL}
SCHEMA_VERSION = max(MIGRATIONS)
# How long a writer waits for the file's write lock. Hooks write on every tool call inside a short
# time budget (8 s for pre-tool), so they pass a shorter wait; a lost hook event is the lesser harm.
LOCK_WAIT_S = 2.0

BATCH = 500
LEASE = timedelta(seconds=60)
MAX_BACKOFF = 300
# Per-event ingest codes that keep the event queued instead of dead (SDD-08 §4.3)
KEEP_QUEUED = frozenset({"E-ING-02"})
# last_error of events held back because the token could not be got or refreshed
AUTH = "AUTH"


class InvalidEvent(ValueError):
    pass


@dataclass
class FlushResult:
    sent: int = 0
    duplicates: int = 0
    rejected: int = 0
    pending: int = 0
    dead: int = 0
    oldest_pending_at: str | None = None
    auth_failed: bool = False
    offline: bool = False

    def data(self) -> dict[str, Any]:
        return {
            "sent": self.sent,
            "duplicates": self.duplicates,
            "rejected": self.rejected,
            "pending": self.pending,
            "dead": self.dead,
            "oldest_pending_at": self.oldest_pending_at,
        }


def validate_event(event: dict[str, Any]) -> None:
    from tsl.schemas.registry import errors, event_schema_id, index

    env_err = errors("event-envelope.v1", event)
    if env_err:
        raise InvalidEvent(f"envelope {env_err[0].pointer}: {env_err[0].message}")
    sid = event_schema_id(event["type"], event["schema_version"])
    if sid not in index():
        raise InvalidEvent(f"no schema for {sid}")
    body_err = errors(sid, event["body"])
    if body_err:
        raise InvalidEvent(f"body {body_err[0].pointer}: {body_err[0].message}")


class Outbox:
    def __init__(
        self,
        path: Path,
        clock: Clock,
        ids: IdFactory,
        strict: bool = False,
        retain_sent_days: int = 7,
        lock_wait_s: float = LOCK_WAIT_S,
    ) -> None:
        self.path = path
        self.clock = clock
        self.ids = ids
        self.strict = strict
        self.retain = timedelta(days=retain_sent_days)
        self.lock_wait_s = lock_wait_s

    def _conn(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(str(self.path), timeout=self.lock_wait_s, isolation_level=None)
        c.execute(f"PRAGMA busy_timeout = {int(self.lock_wait_s * 1000)}")
        # The layout and WAL mode persist in the file, so they are set up only when the file is
        # behind SCHEMA_VERSION (normally: once, when it is created). Running the DDL on every
        # connection made parallel writers (hook calls) fight for the write lock, and
        # `PRAGMA journal_mode` fails with "database is locked" at once instead of waiting.
        try:
            version = c.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                # WAL is a file setting, kept once set, and cannot change inside a transaction.
                # If another process holds the lock it is setting it up too: carry on.
                try:
                    c.execute("PRAGMA journal_mode = WAL")
                except sqlite3.OperationalError as exc:
                    if "locked" not in str(exc):
                        raise
            for step in range(version + 1, SCHEMA_VERSION + 1):
                self._upgrade(c, step)
        except BaseException:
            c.close()
            raise
        return c

    def _upgrade(self, c: sqlite3.Connection, step: int) -> None:
        """Run one layout step and stamp its version in a single transaction, unless another
        process did it first. Retries while the lock is held, bounded by lock_wait_s in total."""
        deadline = time.monotonic() + self.lock_wait_s
        pause = 0.02
        while True:
            try:
                c.execute("BEGIN IMMEDIATE")  # take the write lock before re-reading the version
                try:
                    if c.execute("PRAGMA user_version").fetchone()[0] < step:
                        for stmt in MIGRATIONS[step].split(";"):
                            if stmt.strip():
                                c.execute(stmt)
                        c.execute(f"PRAGMA user_version = {int(step)}")
                    c.execute("COMMIT")
                except BaseException:
                    if c.in_transaction:
                        c.execute("ROLLBACK")
                    raise
                return
            except sqlite3.OperationalError as exc:
                if "locked" not in str(exc) or time.monotonic() + pause > deadline:
                    raise
                time.sleep(pause)
                pause = min(pause * 2, 0.2)

    def enqueue(
        self, type_: str, body: dict[str, Any], run_id: str | None = None, schema_version: int = 1
    ) -> str | None:
        now = iso(self.clock())
        event: dict[str, Any] = {
            "event_id": self.ids.new("evt"),
            "type": type_,
            "schema_version": schema_version,
            "occurred_at": now,
            "body": body,
        }
        if run_id:
            event["run_id"] = run_id
        try:
            validate_event(event)
        except InvalidEvent as exc:
            if self.strict:
                raise TslError(
                    "E-INT-01", f"invalid event {type_}: {exc}", log_id="outbox"
                ) from exc
            return None  # never send bad data; dropping one metric is the lesser harm (SDD-04 §8.3)
        c = self._conn()
        try:
            c.execute(
                "INSERT INTO event (event_id, type, schema_version, run_id, occurred_at, body,"
                " status,"
                " attempts, next_attempt_at, created_at) VALUES (?,?,?,?,?,?, 'pending', 0, ?, ?)",
                (
                    event["event_id"],
                    type_,
                    schema_version,
                    run_id,
                    now,
                    json.dumps(body, sort_keys=True),
                    now,
                    now,
                ),
            )
        finally:
            c.close()
        return str(event["event_id"])

    def enqueue_trusted(self, type_: str, body: dict[str, Any], run_id: str | None = None) -> str:
        """Hook fast path: the body is valid by construction (tests check it)."""
        now = iso(self.clock())
        eid = self.ids.new("evt")
        c = self._conn()
        try:
            c.execute(
                "INSERT INTO event (event_id, type, schema_version, run_id, occurred_at, body,"
                " status,"
                " attempts, next_attempt_at, created_at) VALUES (?,?,1,?,?,?, 'pending', 0, ?, ?)",
                (eid, type_, run_id, now, json.dumps(body, sort_keys=True), now, now),
            )
        finally:
            c.close()
        return eid

    def stats(self) -> dict[str, Any]:
        if not self.path.exists():
            return {
                "pending": 0,
                "dead": 0,
                "oldest_pending_at": None,
                "sent": 0,
                "auth_blocked": 0,
            }
        c = self._conn()
        try:
            rows = dict(c.execute("SELECT status, COUNT(*) FROM event GROUP BY status").fetchall())
            oldest = c.execute(
                "SELECT MIN(created_at) FROM event WHERE status IN ('pending','sending')"
            ).fetchone()[0]
            auth_blocked = c.execute(
                "SELECT COUNT(*) FROM event WHERE status IN ('pending','sending') AND last_error=?",
                (AUTH,),
            ).fetchone()[0]
        finally:
            c.close()
        return {
            "pending": int(rows.get("pending", 0)) + int(rows.get("sending", 0)),
            "dead": int(rows.get("dead", 0)),
            "sent": int(rows.get("sent", 0)),
            "oldest_pending_at": oldest,
            "auth_blocked": int(auth_blocked),
        }

    def due(self) -> int:
        """Events a send would try now, leaving out those held for sign-in (they wait for a full
        flush: session start or end, `tsl events flush`, or a new event's send)."""
        if not self.path.exists():
            return 0
        now = iso(self.clock())
        c = self._conn()
        try:
            return int(
                c.execute(
                    "SELECT COUNT(*) FROM event WHERE "
                    "((status='pending' AND next_attempt_at <= ?) "
                    "OR (status='sending' AND lease_until < ?)) "
                    "AND (last_error IS NULL OR last_error != ?)",
                    (now, now, AUTH),
                ).fetchone()[0]
            )
        finally:
            c.close()

    def events(self, status: str | None = None) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        c = self._conn()
        try:
            q = (
                "SELECT event_id, type, schema_version, run_id, occurred_at, body, status "
                "FROM event"
            )
            rows = c.execute(
                q + (" WHERE status = ?" if status else "") + " ORDER BY created_at, rowid",
                (status,) if status else (),
            ).fetchall()
        finally:
            c.close()
        return [
            {
                "event_id": r[0],
                "type": r[1],
                "schema_version": r[2],
                "run_id": r[3],
                "occurred_at": r[4],
                "body": json.loads(r[5]),
                "status": r[6],
            }
            for r in rows
        ]

    def retry_dead(self) -> int:
        c = self._conn()
        try:
            cur = c.execute(
                "UPDATE event SET status='pending', attempts=0, next_attempt_at=? "
                "WHERE status='dead'",
                (iso(self.clock()),),
            )
            return int(cur.rowcount)
        finally:
            c.close()

    def _lease(self, c: sqlite3.Connection) -> list[tuple[Any, ...]]:
        now = self.clock()
        c.execute("BEGIN IMMEDIATE")
        try:
            rows = c.execute(
                "SELECT event_id, type, schema_version, run_id, occurred_at, body FROM event "
                "WHERE (status='pending' AND next_attempt_at <= ?) "
                "OR (status='sending' AND lease_until < ?) "
                "ORDER BY created_at LIMIT ?",
                (iso(now), iso(now), BATCH),
            ).fetchall()
            for r in rows:
                c.execute(
                    "UPDATE event SET status='sending', lease_until=? WHERE event_id=?",
                    (iso(now + LEASE), r[0]),
                )
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise
        return rows

    def _release(
        self,
        c: sqlite3.Connection,
        ids: list[str],
        error: str | None,
        backoff: bool,
        retry_after: float | None = None,
    ) -> None:
        now = self.clock()
        for eid in ids:
            if backoff:
                attempts = (
                    int(
                        c.execute("SELECT attempts FROM event WHERE event_id=?", (eid,)).fetchone()[
                            0
                        ]
                    )
                    + 1
                )
                delay = retry_after if retry_after is not None else min(2**attempts, MAX_BACKOFF)
                c.execute(
                    "UPDATE event SET status='pending', attempts=?, next_attempt_at=?, "
                    "lease_until=NULL, last_error=? WHERE event_id=?",
                    (attempts, iso(now + timedelta(seconds=delay)), error, eid),
                )
            else:
                # no attempt counted (a login unblocks it at once); keep any earlier error code
                c.execute(
                    "UPDATE event SET status='pending', lease_until=NULL, "
                    "last_error=COALESCE(?, last_error) WHERE event_id=?",
                    (error, eid),
                )

    def flush(
        self,
        token: Callable[[bool], str],
        post: Callable[[str, list[dict[str, Any]]], HttpResult],
        max_seconds: float = 30.0,
        refresh: bool = True,
    ) -> FlushResult:
        """SDD-04 §8.3. `token(force_refresh)` raises TslError E-AUTH-01 when it cannot refresh,
        E-NET-02 when the sign-in provider cannot be reached. With ``refresh`` False a 401 holds
        the batch for sign-in without a refresh (the quick send after a run-changing command)."""
        res = FlushResult()
        deadline = time.monotonic() + max_seconds
        c = self._conn()
        try:
            while time.monotonic() < deadline:
                rows = self._lease(c)
                if not rows:
                    break
                batch = [
                    {
                        "event_id": r[0],
                        "type": r[1],
                        "schema_version": r[2],
                        "occurred_at": r[4],
                        "body": json.loads(r[5]),
                        **({"run_id": r[3]} if r[3] else {}),
                    }
                    for r in rows
                ]
                if not self._send(c, batch, token, post, res, refresh):
                    break
            self.housekeep(c)
        finally:
            c.close()
        s = self.stats()
        res.pending, res.dead, res.oldest_pending_at = (
            s["pending"],
            s["dead"],
            s["oldest_pending_at"],
        )
        return res

    def _send(
        self,
        c: sqlite3.Connection,
        batch: list[dict[str, Any]],
        token: Callable[[bool], str],
        post: Callable[[str, list[dict[str, Any]]], HttpResult],
        res: FlushResult,
        refresh: bool = True,
    ) -> bool:
        ids = [e["event_id"] for e in batch]
        try:
            tok = token(False)
        except TslError as exc:
            return self._token_failed(c, ids, exc, res)
        try:
            r = post(tok, batch)
            if r.status == 401:
                if not refresh:
                    return self._held_for_sign_in(c, ids, res)
                try:
                    tok = token(True)
                except TslError as exc:
                    return self._token_failed(c, ids, exc, res)
                r = post(tok, batch)
                if r.status == 401:
                    return self._held_for_sign_in(c, ids, res)
        except InsightsUnavailable:
            self._release(c, ids, "NET", backoff=True)
            res.offline = True
            return False
        # the service took the token: no event still waits on a login
        c.execute(
            "UPDATE event SET last_error=NULL "
            "WHERE last_error=? AND status IN ('pending','sending')",
            (AUTH,),
        )
        if r.status == 413 and len(batch) > 1:
            self._release(c, ids, None, backoff=False)
            half = len(batch) // 2
            return self._send(
                c, self._relock(c, batch[:half]), token, post, res, refresh
            ) and self._send(c, self._relock(c, batch[half:]), token, post, res, refresh)
        if r.status == 202 and isinstance(r.body, dict):
            now = iso(self.clock())
            rejected = {
                str(x.get("event_id")): str(x.get("code", "E-ING"))
                for x in r.body.get("rejected", [])
                if isinstance(x, dict)
            }
            dups = {str(x) for x in r.body.get("duplicates", [])}
            for eid in ids:
                if eid in rejected and rejected[eid] in KEEP_QUEUED:
                    # SDD-08 §4.3: an unknown schema_version stays queued, because a newer
                    # service may accept it; back off and keep it (never dead, never dropped)
                    self._release(c, [eid], rejected[eid][:40], backoff=True)
                    res.rejected += 1
                elif eid in rejected:
                    c.execute(
                        "UPDATE event SET status='dead', last_error=?, lease_until=NULL "
                        "WHERE event_id=?",
                        (rejected[eid][:40], eid),
                    )
                    res.rejected += 1
                else:
                    c.execute(
                        "UPDATE event SET status='sent', sent_at=?, lease_until=NULL "
                        "WHERE event_id=?",
                        (now, eid),
                    )
                    if eid in dups:
                        res.duplicates += 1
                    else:
                        res.sent += 1
            return True
        retry_after = None
        if r.status == 429:
            try:
                retry_after = float(r.headers.get("Retry-After", r.headers.get("retry-after", "")))
            except ValueError:
                retry_after = None
        self._release(c, ids, f"HTTP-{r.status}", backoff=True, retry_after=retry_after)
        res.offline = True
        return False

    def _token_failed(
        self, c: sqlite3.Connection, ids: list[str], exc: TslError, res: FlushResult
    ) -> bool:
        """No token: a sign-in provider that cannot be reached (E-NET-02) is a network failure,
        with back-off; anything else holds the events for sign-in."""
        if exc.code == "E-NET-02":
            self._release(c, ids, "NET", backoff=True)
            res.offline = True
            return False
        return self._held_for_sign_in(c, ids, res)

    def _held_for_sign_in(self, c: sqlite3.Connection, ids: list[str], res: FlushResult) -> bool:
        self._release(c, ids, AUTH, backoff=False)
        res.auth_failed = True
        return False

    def _relock(self, c: sqlite3.Connection, batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
        lease = iso(self.clock() + LEASE)
        for e in batch:
            c.execute(
                "UPDATE event SET status='sending', lease_until=? WHERE event_id=?",
                (lease, e["event_id"]),
            )
        return batch

    def housekeep(self, c: sqlite3.Connection) -> None:
        """Delete sent rows older than retain_sent_days. Pending rows are never deleted."""
        cutoff = iso(self.clock() - self.retain)
        c.execute("DELETE FROM event WHERE status='sent' AND sent_at < ?", (cutoff,))

    def oldest_pending_age(self) -> timedelta | None:
        s = self.stats()
        if not s["oldest_pending_at"]:
            return None
        return self.clock() - parse_iso(str(s["oldest_pending_at"]))


def now_utc(clock: Clock) -> datetime:
    return clock()
