"""0009_pods_v2: pods become forward-deployed teams (pod.v2, SDD-10 §8).

A pod is now catalogue content only: name, short name, description, team roles, AI Skill Library
summary and skill areas, and business problems. It has no agents, workflows, people, status, kind
or versions, so pod_versions, pod_agents, pod_agent_skills and pod_workflows go, and the whole
definition is kept on the pods row (`definition`, written by the catalogue sync).

The four pod.v1 pods are removed. No run ever referenced them; if one does, the upgrade stops and
names them rather than unlinking a run from its pod. runs.pod_id keeps its foreign key;
runs.pod_version stays for old rows and is no longer written.

Revision ID: 0009_pods_v2
Revises: 0008_product_ci_checks
"""

from __future__ import annotations

from alembic import op

revision = "0009_pods_v2"
down_revision = "0008_product_ci_checks"
branch_labels = None
depends_on = None

OLD_PODS = (
    "'brownfield-change-pod', 'greenfield-feature-pod', 'quality-security-pod', 'ux-review-pod'"
)

GUARD = f"""
DO $$
DECLARE n bigint; ids text;
BEGIN
  SELECT count(*), string_agg(DISTINCT pod_id, ', ') INTO n, ids
  FROM runs WHERE pod_id IN ({OLD_PODS});
  IF n > 0 THEN
    RAISE EXCEPTION '0009_pods_v2: % run(s) reference the removed pods (%); decide what to do with them first', n, ids;
  END IF;
END $$;
"""


def _exec(sql: str) -> None:
    """Run raw SQL on the migration connection (no placeholder parsing; PL/pgSQL uses %)."""
    cur = op.get_bind().connection.dbapi_connection.cursor()  # type: ignore[union-attr]
    try:
        cur.execute(sql)
    finally:
        cur.close()


def upgrade() -> None:
    _exec(GUARD)
    _exec("DROP TABLE pod_agent_skills, pod_agents, pod_workflows, pod_versions")
    _exec(f"DELETE FROM pods WHERE id IN ({OLD_PODS})")
    _exec(
        "ALTER TABLE pods "
        "DROP COLUMN kind, DROP COLUMN status, DROP COLUMN owner_pseudonym, "
        "DROP COLUMN current_version, "
        "ADD COLUMN sort_order int NOT NULL DEFAULT 99, "
        "ADD COLUMN definition jsonb NOT NULL DEFAULT '{}'::jsonb, "
        "ADD COLUMN source_sha text"
    )
    _exec("SELECT insights_apply_grants()")


def downgrade() -> None:
    raise RuntimeError("Migrations are forward-only (SDD-08 §11.1).")
