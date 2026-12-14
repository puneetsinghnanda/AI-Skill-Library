"""Pods: E08, E09, E11, E12 (SDD-09 §5.6.8, SDD-10 §6).

A pod (pod.v2) is a forward-deployed team described in the catalogue: everyone with a grant sees
every pod, with the same fields. Runs of a pod (E11) and the fit check (E12) stay engineer-only.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Path, Query, Request
from sqlalchemy import Connection, text

from app.api.deps import portal_read
from app.api.v1.read.runs import list_runs
from app.auth.principal import Principal
from app.config import Settings
from app.db import tx
from app.errors import ServiceError
from app.read.access import require_any_grant, require_engineer_family, systems_filter
from app.read.common import decode_cursor, envelope, limit_of, page

router = APIRouter(tags=["read"])
POD_ID = r"^[a-z][a-z0-9-]{2,60}$"


def _body(r: Any, engagements: int | None = None) -> dict[str, Any]:
    d = r.definition or {}
    lib = d.get("skill_library") or {}
    out: dict[str, Any] = {
        "id": r.id,
        "name": d.get("name") or r.title,
        "short_name": d.get("short_name") or r.title,
        "description": d.get("description"),
        "team": list(d.get("team") or []),
        "skill_library": {
            "summary": lib.get("summary"),
            "skills": list(lib.get("skills") or []),
        },
        "business_problems": list(d.get("business_problems") or []),
    }
    if engagements is not None:
        out["engagements"] = engagements
    return out


@router.get("/v1/catalogue/pods", summary="E08 pod cards (class A)")
def catalogue_pods(
    request: Request,
    sort: str = Query(default="order", pattern="^(order|featured)$"),
    limit: int | None = Query(default=None),
    cursor: str | None = Query(default=None),
    p: Principal = Depends(portal_read),
) -> dict[str, Any]:
    s: Settings = request.app.state.settings
    n = limit_of(limit)
    filters = {"sort": sort}
    after = decode_cursor(cursor, filters)
    with tx("read", s) as conn:
        sc = p.scope(conn, s)
        require_any_grant(sc)
        eng = {
            r.pod_id: int(r.n)
            for r in conn.execute(
                text("SELECT pod_id, count(*) AS n FROM mv_pod_engagement GROUP BY 1")
            ).all()
        }
        rows = list(conn.execute(text("SELECT id, title, sort_order, definition FROM pods")).all())

    def key(r: Any) -> list[Any]:
        if sort == "featured":
            return [-eng.get(r.id, 0), r.sort_order, r.id]
        return [r.sort_order, r.id]

    rows.sort(key=key)
    if after is not None:
        rows = [r for r in rows if key(r) > after]
    rows = rows[: n + 1]
    keys = {r.id: key(r) for r in rows}
    items = [_body(r, eng.get(r.id, 0)) for r in rows]
    items, pg = page(items, n, lambda it: keys[it["id"]], filters)
    return envelope({"items": items}, meta={"scope": {"level": "org"}}, page=pg)


def _pod(conn: Connection, pod_id: str) -> Any:
    row = conn.execute(
        text("SELECT id, title, sort_order, definition FROM pods WHERE id = :p"), {"p": pod_id}
    ).first()
    if row is None:
        raise ServiceError("E-API-04", "Pod not found")
    return row


@router.get("/v1/pods/{pod_id}", summary="E09 pod detail (class A)")
def pod_detail(
    request: Request, pod_id: str = Path(pattern=POD_ID), p: Principal = Depends(portal_read)
) -> dict[str, Any]:
    s: Settings = request.app.state.settings
    with tx("read", s) as conn:
        sc = p.scope(conn, s)
        require_any_grant(sc)
        r = _pod(conn, pod_id)
    return envelope(_body(r), meta={"scope": {"level": "org"}})


@router.get("/v1/pods/{pod_id}/runs", summary="E11 active runs of a pod, scoped (class B)")
def pod_runs(
    request: Request,
    pod_id: str = Path(pattern=POD_ID),
    status: str | None = Query(default=None),
    include: str | None = Query(default=None),
    limit: int | None = Query(default=None),
    cursor: str | None = Query(default=None),
    p: Principal = Depends(portal_read),
) -> dict[str, Any]:
    s: Settings = request.app.state.settings
    with tx("read", s) as conn:
        sc = p.scope(conn, s)
        require_engineer_family(sc)
        _pod(conn, pod_id)
    return list_runs(
        request,
        p,
        project=None,
        system=None,
        status=status,
        workflow=None,
        pod=pod_id,
        owner=None,
        period_key=None,
        include=include,
        limit=limit,
        cursor=cursor,
        route="/v1/pods/{pod_id}/runs",
    )


@router.get("/v1/pods/{pod_id}/fit", summary="E12 fit check for a system (class B)")
def fit(
    request: Request,
    pod_id: str = Path(pattern=POD_ID),
    system: str = Query(pattern=r"^SYS-[0-9A-Z]{2,8}$"),
    p: Principal = Depends(portal_read),
) -> dict[str, Any]:
    """A pod.v2 pod declares no machine-checkable requirements, so the list is empty; the
    endpoint still checks access to the pod and the system."""
    s: Settings = request.app.state.settings
    with tx("read", s) as conn:
        sc = p.scope(conn, s)
        require_engineer_family(sc)
        systems_filter(sc, None, system)
        _pod(conn, pod_id)
    return envelope(
        {"pod_id": pod_id, "system": system, "checks": []}, meta={"scope": {"level": "systems"}}
    )
