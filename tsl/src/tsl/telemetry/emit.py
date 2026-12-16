"""Queue events from services. Honours tsl.yaml telemetry.enabled; never fails a command."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

from tsl.core.errors import TslError
from tsl.core.runtime import Runtime
from tsl.insights.client import HttpInsightsClient


def emit(
    rt: Runtime, type_: str, body: dict[str, Any], run_id: str | None = None, enabled: bool = True
) -> None:
    if not enabled:
        return
    try:
        rt.outbox().enqueue(type_, body, run_id)
    except TslError:
        raise
    except Exception as exc:  # outbox trouble must not break the command (R-04)
        rt.warn(f"outbox unavailable: {type(exc).__name__}")


def flush(rt: Runtime, max_seconds: float, quick: bool = False) -> Any:
    """Send queued events. ``quick`` (after a run-changing command): no token refresh on a 401,
    and each POST is capped at QUICK_POST_SECONDS, so one send cannot stall the command."""

    def token(force: bool) -> str:
        return rt.identity().silent_token(force_refresh=force)

    post = rt.insights.post_events
    if quick and isinstance(rt.insights, HttpInsightsClient):
        quick_client = HttpInsightsClient(
            rt.insights.base, min(rt.insights.timeout, QUICK_POST_SECONDS)
        )
        post = quick_client.post_events
    return rt.outbox().flush(token, post, max_seconds, refresh=not quick)


def flush_quietly(rt: Runtime, max_seconds: float = 1.5) -> None:
    """Best-effort flush: never raises; unsent events stay queued (R-04)."""
    with contextlib.suppress(Exception):
        flush(rt, max_seconds)


# Seconds a run-changing command may spend sending queued events before it returns.
SEND_SOON_SECONDS = 2.0
# Timeout of one POST /v1/events in that send (the deadline is only checked between batches).
QUICK_POST_SECONDS = 2.0


def send_soon(get_rt: Callable[[], Runtime]) -> None:
    """Best-effort send after a command that changes a run, so the portal shows the change without
    waiting for the session to end. Silent: no output, never raises; unsent events stay queued.
    Sends only when an event is due and not held for sign-in, so a run whose events wait on a
    login does not pay a send on every `tsl next`."""
    try:
        rt = get_rt()
        if rt.outbox().due():
            flush(rt, max_seconds=SEND_SOON_SECONDS, quick=True)
    except Exception:  # noqa: S110 - events stay queued (R-04)
        pass
