"""run-state.v1 persistence: optimistic rev, atomic writes, same-machine lock (SDD-02 §11.2)."""

from __future__ import annotations

import contextlib
import os
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from tsl.core.clock import iso
from tsl.core.errors import TslError
from tsl.core.jsonio import read_json, write_json
from tsl.core.paths import state_path
from tsl.core.repo import Companion
from tsl.core.runtime import Runtime

# Parallel forked steps (ut and secrev) call tsl at the same time, and tsl verify holds the run's
# lock for a whole check run, so a second caller waits rather than failing at once.
LOCAL_WAIT_S = 60.0
OPEN = ("RUNNING", "PAUSED_INPUT", "PAUSED_APPROVAL")


class RevConflict(Exception):
    pass


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


class RunStore:
    def __init__(self, rt: Runtime, comp: Companion, run_id: str) -> None:
        self.rt = rt
        self.comp = comp
        self.run_id = run_id
        self.path = comp.path(state_path(run_id))

    def exists(self) -> bool:
        return self.path.is_file()

    def load(self) -> dict[str, Any]:
        if not self.path.is_file():
            raise TslError("E-RUN-04", run_id=self.run_id)
        from tsl.schemas.registry import errors, readable

        data = read_json(self.path)
        sid = readable(str(data.get("schema", "")), state_path(self.run_id))
        errs = errors(sid or "run-state.v1", data)
        if errs:
            raise TslError(
                "E-CFG-01",
                file=state_path(self.run_id),
                pointer=errs[0].pointer,
                reason=errs[0].message,
            )
        return dict(data)

    def save(self, state: dict[str, Any], expected_rev: int) -> dict[str, Any]:
        from tsl.schemas.registry import errors

        current: dict[str, Any] = {}
        if self.path.is_file():
            current = read_json(self.path)
            if int(current.get("rev", 0)) != expected_rev:
                raise RevConflict()
        state["rev"] = expected_rev + 1
        now = iso(self.rt.clock())
        state["updated_at"] = now
        state["heartbeat_at"] = now
        errs = errors("run-state.v1", state)
        if errs:
            raise TslError(
                "E-INT-01",
                f"state would be invalid: {errs[0].pointer} {errs[0].message}",
                log_id="state",
            )
        write_json(self.path, state)
        if current.get("status") in OPEN and state.get("status") not in OPEN:
            self._close_asks(now)
        return state

    def _close_asks(self, now: str) -> None:
        """The run ended: an IDE question still open (a subagent's dismissed dialog) ends now,
        so its wait has a real end that a later save (tsl state repair) cannot move. B2."""
        from tsl.approvals import ide_questions

        with contextlib.suppress(Exception):  # best effort, like every ask record
            ide_questions.close_open(
                self.comp.root, self.run_id, reason="run-ended", at=now, every_agent=True
            )

    def update(self, fn: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
        """Re-read rev, apply, write rev+1; re-apply once on conflict, then E-RUN-11.

        Under the run's local lock, so two tsl processes (parallel forked steps) never both
        write over the same rev; a caller that already holds the lock keeps it."""
        with self.local_lock():
            for _ in range(2):
                st = self.load()
                rev = int(st["rev"])
                fn(st)
                try:
                    return self.save(st, rev)
                except RevConflict:
                    continue
        raise TslError("E-RUN-11", run_id=self.run_id)

    def local_lock(self) -> contextlib.AbstractContextManager[None]:
        """runs/<run_id>/.local.lock with O_CREAT|O_EXCL; wait up to LOCAL_WAIT_S; dead pid
        removed. Re-entrant within one process."""
        return file_lock(
            self.comp.path(f"runs/{self.run_id}/.local.lock"),
            lambda: TslError("E-RUN-11", run_id=self.run_id),
        )


# Lock files this process holds, by thread, with their depth (re-entrant).
_HELD: dict[tuple[str, int], int] = {}


@contextlib.contextmanager
def file_lock(p: Path, busy: Callable[[], Exception], wait: float | None = None) -> Iterator[None]:
    """A lock file with O_CREAT|O_EXCL holding our pid; a dead holder's file is removed.
    Waits up to `wait` seconds (LOCAL_WAIT_S), then raises busy(). Re-entrant per process."""
    key = (os.path.normcase(str(p)), threading.get_ident())
    if _HELD.get(key):
        _HELD[key] += 1
        try:
            yield
        finally:
            _HELD[key] -= 1
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + (LOCAL_WAIT_S if wait is None else wait)
    while True:
        try:
            fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except PermissionError:
            # Windows: the holder is deleting the file right now (delete pending). Try again.
            if time.monotonic() >= deadline:
                raise busy() from None
            time.sleep(0.05)
            continue
        except FileExistsError:
            try:
                text = p.read_text().strip()
                pid = int(text or "0")
                fresh = not text and time.time() - p.stat().st_mtime < 2.0
            except ValueError:
                pid, fresh = 0, False
            except OSError:  # gone or being deleted: try again
                pid, fresh = 0, True
            if fresh:  # just created, its pid not written yet: the holder is alive
                pid = os.getpid()
            if not _pid_alive(pid):
                with contextlib.suppress(OSError):
                    p.unlink()
                continue
            if time.monotonic() >= deadline:
                raise busy() from None
            time.sleep(0.1)
    _HELD[key] = 1
    try:
        yield
    finally:
        _HELD.pop(key, None)
        with contextlib.suppress(OSError):
            p.unlink()


def git_lock(comp: Companion) -> contextlib.AbstractContextManager[None]:
    """One companion git commit and push at a time on this machine (two runs, or two tsl
    processes of one run, finishing together would race on .git/index.lock)."""
    return file_lock(
        comp.path(".tsl/git.lock"),
        lambda: TslError("E-GIT-01", "another tsl command is committing to the companion repo"),
        wait=120.0,
    )


# ------------------------------------------------------------------ open steps
# A run has one open step (state.cursor), or several when tsl next --all opened forked steps
# side by side (state.cursors, in the order they opened; cursor is always the first of them).


def open_steps(state: dict[str, Any]) -> list[dict[str, Any]]:
    """[{step, attempt}] of every open step; cursors when set, else the single cursor."""
    cs = state.get("cursors")
    if cs:
        return [dict(c) for c in cs]
    cur = state.get("cursor")
    return [dict(cur)] if cur else []


def open_step(state: dict[str, Any], step: str) -> dict[str, Any] | None:
    """The open {step, attempt} of this step, or None when it is not open."""
    return next((c for c in open_steps(state) if c.get("step") == step), None)


def _set_open(state: dict[str, Any], cs: list[dict[str, Any]]) -> None:
    state["cursor"] = cs[0] if cs else None
    if len(cs) > 1:
        state["cursors"] = cs
    else:  # one open step or none: the state looks exactly as before parallel steps
        state.pop("cursors", None)


def add_open(state: dict[str, Any], step: str, attempt: int) -> None:
    cs = [c for c in open_steps(state) if c.get("step") != step]
    _set_open(state, [*cs, {"step": step, "attempt": attempt}])


def close_step(state: dict[str, Any], step: str) -> None:
    """The step was decided: it is no longer open, the others stay open."""
    _set_open(state, [c for c in open_steps(state) if c.get("step") != step])


def close_all(state: dict[str, Any]) -> None:
    _set_open(state, [])


def close_decided(state: dict[str, Any], step: str) -> None:
    """After tsl decide on this step: a finished run (ABORT) has no open step; otherwise only
    this step closes and parallel steps stay open (a pause, too, keeps them for later)."""
    if state["status"] == "COMPLETED":
        close_all(state)
    else:
        close_step(state, step)


def find_step(state: dict[str, Any], sid: str) -> dict[str, Any]:
    steps: list[dict[str, Any]] = state["steps"]
    for s in steps:
        if s["id"] == sid:
            return s
    raise TslError("E-RUN-09", step=sid, run_id=state["run_id"])


def latest(step: dict[str, Any]) -> dict[str, Any] | None:
    attempts: list[dict[str, Any]] = step.get("attempts") or []
    return attempts[-1] if attempts else None


def final_ok_attempt(step: dict[str, Any]) -> dict[str, Any] | None:
    """Latest attempt with PASS/PWF, or the latest when the step was ACCEPTED at a gate."""
    attempts: list[dict[str, Any]] = step.get("attempts", [])
    for a in attempts[::-1]:
        if a.get("outcome") in ("PASS", "PASS-WITH-FINDINGS"):
            return a
        if step.get("status") == "ACCEPTED" and a.get("outcome") == "ESCALATE":
            return a
    return None


def all_runs(comp: Companion) -> list[str]:
    runs = comp.path("runs")
    if not runs.is_dir():
        return []
    return sorted(
        p.name for p in runs.iterdir() if p.name.startswith("run_") and (p / "state.json").is_file()
    )


def read_state_raw(comp: Companion, run_id: str) -> dict[str, Any] | None:
    p = comp.path(state_path(run_id))
    if not p.is_file():
        return None
    data = read_json(p)
    return data if isinstance(data, dict) else None


def write_new(rt: Runtime, comp: Companion, state: dict[str, Any]) -> None:
    from tsl.schemas.registry import errors

    errs = errors("run-state.v1", state)
    if errs:
        raise TslError(
            "E-INT-01", f"state invalid: {errs[0].pointer} {errs[0].message}", log_id="state"
        )
    write_json(comp.path(state_path(state["run_id"])), state)
