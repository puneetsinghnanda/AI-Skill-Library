"""0009_pods_v2 (SDD-10 §8): the old pods go, and a run that references one stops the upgrade."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.engine import Engine

from app.config import Settings
from tests.conftest import PG, SERVICE

DB = "insights_mig0009"
RUN_ID = "run_01HZY0000000000000000000AA"


def _alembic(url: str, target: str) -> None:
    from alembic.config import Config

    from alembic import command

    cfg = Config(str(SERVICE / "alembic.ini"))
    cfg.set_main_option("script_location", str(SERVICE / "alembic"))
    cfg.attributes["url"] = url
    command.upgrade(cfg, target)


@pytest.fixture()
def at_0008(pg: PG, migrated: Settings) -> Iterator[tuple[str, Engine]]:
    su = create_engine(pg.url(), isolation_level="AUTOCOMMIT")
    with su.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {DB}"))
        c.execute(text(f"CREATE DATABASE {DB} OWNER insights_owner"))
    url = make_url(migrated.database_url("owner")).set(database=DB).render_as_string(False)
    _alembic(url, "0008_product_ci_checks")
    eng = create_engine(url)
    with eng.begin() as c:
        c.execute(
            text(
                "INSERT INTO pods (id, title, kind, status) VALUES "
                "('brownfield-change-pod', 'Brownfield Change Pod', 'brownfield', 'draft'), "
                "('ux-review-pod', 'UX Review Pod', 'ux', 'draft')"
            )
        )
    yield url, eng
    eng.dispose()
    with su.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)"))
    su.dispose()


def test_upgrade_removes_the_old_pods(at_0008: tuple[str, Engine]) -> None:
    url, eng = at_0008
    with eng.begin() as c:
        c.execute(text("INSERT INTO runs (id) VALUES (:r)"), {"r": RUN_ID})
    _alembic(url, "head")
    with eng.connect() as c:
        assert c.execute(text("SELECT count(*) FROM pods")).scalar_one() == 0
        assert c.execute(text("SELECT count(*) FROM runs")).scalar_one() == 1
        cols = set(
            c.execute(
                text("SELECT column_name FROM information_schema.columns WHERE table_name = 'pods'")
            ).scalars()
        )
        assert cols == {"id", "title", "sort_order", "definition", "source_sha"}
        assert c.execute(text("SELECT to_regclass('pod_versions')")).scalar() is None


def test_upgrade_stops_when_a_run_references_an_old_pod(at_0008: tuple[str, Engine]) -> None:
    url, eng = at_0008
    with eng.begin() as c:
        c.execute(text("INSERT INTO runs (id, pod_id) VALUES (:r, 'ux-review-pod')"), {"r": RUN_ID})
    with pytest.raises(Exception, match="reference the removed pods"):
        _alembic(url, "head")
    with eng.connect() as c:  # nothing changed
        assert c.execute(text("SELECT pod_id FROM runs")).scalar_one() == "ux-review-pod"
        assert c.execute(text("SELECT count(*) FROM pods")).scalar_one() == 2
