"""Readable names for clients, projects and systems (migration 0009, C-09 as revised).

Codes stay the identifiers; names are set by admins and shown by the portal.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.config import Settings
from app.ingest.denylist import name_hashes
from tests.conftest import PG, SERVICE, Person, TokenFactory, bearer, rand_code


def _admin(token: TokenFactory, people: dict[str, Person]) -> dict[str, str]:
    a = people["admin"]
    return bearer(token(a.oid, a.roles, client="portal"))


def _new_project(client: TestClient, h: dict[str, str], name: str) -> str:
    code = rand_code("PRJ-")
    r = client.post(
        "/v1/admin/projects", headers=h, json={"client": "CL-DEMO", "code": code, "name": name}
    )
    assert r.status_code == 201, r.text
    assert r.json()["name"] == name
    return code


def test_name_required_and_trimmed(
    client: TestClient, token: TokenFactory, people: dict[str, Person], world: Any
) -> None:
    h = _admin(token, people)
    code = rand_code("PRJ-")
    r = client.post("/v1/admin/projects", headers=h, json={"client": "CL-DEMO", "code": code})
    assert r.status_code == 400 and r.json()["code"] == "E-API-01"
    r = client.post(
        "/v1/admin/projects", headers=h, json={"client": "CL-DEMO", "code": code, "name": "   "}
    )
    assert r.status_code == 400
    r = client.post(
        "/v1/admin/projects",
        headers=h,
        json={"client": "CL-DEMO", "code": code, "name": "  Trimmed  "},
    )
    assert r.status_code == 201 and r.json()["name"] == "Trimmed"
    r = client.post(
        "/v1/admin/systems",
        headers=h,
        json={
            "project": code,
            "code": rand_code("SYS-"),
            "domain": "digital",
            "companion_repo": "example-org/x-companion",
        },
    )
    assert r.status_code == 400


def test_names_unique_within_parent_ignoring_case(
    client: TestClient, token: TokenFactory, people: dict[str, Person], world: Any
) -> None:
    h = _admin(token, people)
    # The fixture's project is "Demo project" under CL-DEMO.
    r = client.post(
        "/v1/admin/projects",
        headers=h,
        json={"client": "CL-DEMO", "code": rand_code("PRJ-"), "name": "DEMO PROJECT"},
    )
    assert r.status_code == 400 and r.json()["detail"] == "Name already used"
    # Same project name under another client is fine.
    other = rand_code("CL-")
    assert (
        client.post(
            "/v1/admin/clients", headers=h, json={"code": other, "name": f"Other {other}"}
        ).status_code
        == 201
    )
    r = client.post(
        "/v1/admin/projects",
        headers=h,
        json={"client": other, "code": rand_code("PRJ-"), "name": "Demo project"},
    )
    assert r.status_code == 201, r.text
    # Client names are unique overall.
    r = client.post(
        "/v1/admin/clients",
        headers=h,
        json={"code": rand_code("CL-"), "name": "northwind quillfeather"},
    )
    assert r.status_code == 400 and r.json()["detail"] == "Name already used"
    # System names are unique within their project.
    r = client.post(
        "/v1/admin/systems",
        headers=h,
        json={
            "project": world.project,
            "code": rand_code("SYS-"),
            "name": "order TRACKING",
            "domain": "digital",
            "companion_repo": "example-org/y-companion",
        },
    )
    assert r.status_code == 400 and r.json()["detail"] == "Name already used"


def test_duplicate_repo_is_not_a_name_clash(
    client: TestClient, token: TokenFactory, people: dict[str, Person], world: Any
) -> None:
    h = _admin(token, people)
    repo = {"name": "web", "github_full_name": "example-org/web"}
    r = client.post(
        "/v1/admin/systems",
        headers=h,
        json={
            "project": world.project,
            "code": rand_code("SYS-"),
            "name": f"Unique {rand_code('N-')}",
            "domain": "digital",
            "companion_repo": "example-org/z-companion",
            "product_repos": [repo, repo],
        },
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "System code or repo already exists"


def test_rename_project_and_system(
    client: TestClient,
    token: TokenFactory,
    people: dict[str, Person],
    world: Any,
    owner_db: Engine,
) -> None:
    h = _admin(token, people)
    code = _new_project(client, h, "Before rename")
    r = client.patch(f"/v1/admin/projects/{code}", headers=h, json={"name": "After rename"})
    assert r.status_code == 200 and r.json() == {"code": code, "name": "After rename"}
    listed = client.get("/v1/admin/projects", headers=h, params={"client": "CL-DEMO", "limit": 100})
    assert {"code": code, "name": "After rename"}.items() <= next(
        p for p in listed.json()["data"]["items"] if p["code"] == code
    ).items()
    # Clash with a sibling, unknown code, bad code, code is not editable.
    r = client.patch(f"/v1/admin/projects/{code}", headers=h, json={"name": "Demo project"})
    assert r.status_code == 400 and r.json()["detail"] == "Name already used"
    assert (
        client.patch("/v1/admin/projects/PRJ-NONE", headers=h, json={"name": "x"}).status_code
        == 404
    )
    assert client.patch("/v1/admin/projects/nope", headers=h, json={"name": "x"}).status_code == 400
    r = client.patch(f"/v1/admin/projects/{code}", headers=h, json={"name": "y", "code": "PRJ-NEW"})
    assert r.status_code == 400
    # Only admins may rename.
    lead = people["lead"]
    r = client.patch(
        f"/v1/admin/projects/{code}",
        headers=bearer(token(lead.oid, lead.roles, client="portal")),
        json={"name": "Hijack"},
    )
    assert r.status_code == 403
    sys_code = rand_code("SYS-")
    r = client.post(
        "/v1/admin/systems",
        headers=h,
        json={
            "project": code,
            "code": sys_code,
            "name": "Billing",
            "domain": "digital",
            "companion_repo": "example-org/billing-companion",
        },
    )
    assert r.status_code == 201 and r.json()["name"] == "Billing"
    r = client.patch(f"/v1/admin/systems/{sys_code}", headers=h, json={"name": "Billing v2"})
    assert r.status_code == 200 and r.json()["name"] == "Billing v2"
    with owner_db.connect() as c:
        rows = c.execute(
            text(
                "SELECT action, before, after FROM audit_log WHERE target = ANY(:t) "
                "AND action LIKE '%_rename' ORDER BY at"
            ),
            {"t": [code, sys_code]},
        ).all()
    assert [(r.action, r.before, r.after) for r in rows] == [
        ("project_rename", {"name": "Before rename"}, {"name": "After rename"}),
        ("system_rename", {"name": "Billing"}, {"name": "Billing v2"}),
    ]


def test_unnamed_project_can_be_named(
    client: TestClient,
    token: TokenFactory,
    people: dict[str, Person],
    world: Any,
    owner_db: Engine,
) -> None:
    """Records from before 0009 have no name; the lists show null until an admin sets one."""
    h = _admin(token, people)
    code = rand_code("PRJ-")
    with owner_db.begin() as c:
        c.execute(
            text(
                "INSERT INTO projects (client_id, code) SELECT id, :p FROM clients "
                "WHERE code = 'CL-DEMO'"
            ),
            {"p": code},
        )
    items = client.get(
        "/v1/admin/projects", headers=h, params={"client": "CL-DEMO", "limit": 100}
    ).json()["data"]["items"]
    assert next(p for p in items if p["code"] == code)["name"] is None
    r = client.patch(f"/v1/admin/projects/{code}", headers=h, json={"name": "Named later"})
    assert r.status_code == 200
    with owner_db.connect() as c:
        before = c.execute(
            text("SELECT before FROM audit_log WHERE target = :t AND action = 'project_rename'"),
            {"t": code},
        ).scalar_one()
    assert before == {"name": None}


def test_client_rename_keeps_old_name_on_denylist(
    client: TestClient, token: TokenFactory, people: dict[str, Person], world: Any
) -> None:
    h = _admin(token, people)
    code = rand_code("CL-")
    old, new = f"Quillon Old {code}", f"Quillon New {code}"
    assert (
        client.post("/v1/admin/clients", headers=h, json={"code": code, "name": old}).status_code
        == 201
    )
    r = client.patch(f"/v1/admin/clients/{code}", headers=h, json={"name": new})
    assert r.status_code == 200 and r.json()["name"] == new and r.json()["denylist_version"]
    lead = people["lead"]
    d = client.get("/v1/policy/denylist", headers=bearer(token(lead.oid, lead.roles))).json()
    salt = bytes.fromhex(d["salt"])
    hashes = set(d["hashes"])
    assert name_hashes(salt, old) <= hashes  # the old name stays blocked
    assert name_hashes(salt, new) <= hashes
    clients = client.get("/v1/admin/clients", headers=h, params={"limit": 100}).json()
    assert next(c for c in clients["data"]["items"] if c["code"] == code)["name"] == new


def test_read_api_returns_names(
    client: TestClient, token: TokenFactory, people: dict[str, Person], world: Any
) -> None:
    eng = people["eng"]
    h = bearer(token(eng.oid, eng.roles, client="portal"))
    me = client.get("/v1/me", headers=h).json()["data"]
    project = next(p for p in me["scope"]["projects"] if p["code"] == world.project)
    assert project["name"] == "Demo project"
    assert {"code": world.system, "name": "Order tracking", "domain": "digital"} in project[
        "systems"
    ]
    role = next(r for r in me["roles"] if r["scope"] == world.system)
    assert role["scope_name"] == "Order tracking"
    home = client.get("/v1/me/home", headers=h)
    assert home.status_code == 200, home.text
    body = home.json()
    assert body["meta"]["scope"]["names"][world.system] == "Order tracking"
    assert body["meta"]["scope"]["names"][world.project] == "Demo project"
    assert {s["system_name"] for s in body["data"]["systems"]} >= {"Order tracking"}
    runs = client.get("/v1/runs", headers=h, params={"limit": 100}).json()
    for item in runs["data"]["items"]:
        if item["system"] == world.system:
            assert item["system_name"] == "Order tracking"
            assert item["project_name"] == "Demo project"


def test_migration_names_existing_clients_by_code(pg: PG, settings: Settings) -> None:
    """0009 names existing clients by their code and drops the encrypted column, with no data key."""
    from alembic.config import Config

    from alembic import command
    from app.crypto import encrypt

    db = "insights_mig0009"
    su = create_engine(pg.url(), isolation_level="AUTOCOMMIT")
    with su.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {db}"))
        c.execute(text(f"CREATE DATABASE {db} OWNER insights_owner"))
    su.dispose()
    url = settings.database_url("owner").replace("/insights?", f"/{db}?")
    cfg = Config(str(SERVICE / "alembic.ini"))
    cfg.set_main_option("script_location", str(SERVICE / "alembic"))
    cfg.attributes["url"] = url
    command.upgrade(cfg, "0008_product_ci_checks")
    eng = create_engine(url)
    # Two old names that clash ignoring case no longer matter: neither is read.
    enc, _k = encrypt(settings, "Harrowgate Lumen")
    enc2, _k = encrypt(settings, "HARROWGATE LUMEN ")
    with eng.begin() as c:
        c.execute(
            text(
                "INSERT INTO clients (code, display_name_enc) VALUES ('CL-MIG', :a), ('CL-MIG2', :b)"
            ),
            {"a": enc, "b": enc2},
        )
    command.upgrade(cfg, "head")
    with eng.connect() as c:
        assert dict(
            c.execute(text("SELECT code, name FROM clients WHERE code LIKE 'CL-MIG%'")).all()
        ) == {"CL-MIG": "CL-MIG", "CL-MIG2": "CL-MIG2"}
        cols = set(
            c.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'clients'"
                )
            ).scalars()
        )
    eng.dispose()
    assert "name" in cols and "display_name_enc" not in cols


@pytest.mark.parametrize("sql", ["SELECT name FROM clients LIMIT 1"])
def test_read_role_can_read_client_name(migrated: Settings, sql: str) -> None:
    from app.db import engine

    with engine("read", migrated).connect() as c:
        c.execute(text(sql))
