"""0009_entity_names: readable names for clients, projects and systems (C-09 as revised).

Codes stay the only identifiers in the backend, tsl, events and grants. Names are a portal display
layer set by admins:

- ``clients.name`` replaces the encrypted ``clients.display_name_enc``. The existing value is
  decrypted here with the service data key, so it needs the same secret store as the api. The name
  stays on the client-name denylist (``client_denylist``), so tsl still blocks it in repos and
  artifacts.
- ``projects.name`` and ``systems.name`` are new and nullable: records made before this revision
  have no name until an admin sets one, and the portal shows the code until then. The admin API
  requires a name for every new record.
- Names are unique ignoring case: clients overall, projects within their client, systems within
  their project.

Revision ID: 0009_entity_names
Revises: 0008_product_ci_checks
"""

from __future__ import annotations

from sqlalchemy import text

from alembic import op

revision = "0009_entity_names"
down_revision = "0008_product_ci_checks"
branch_labels = None
depends_on = None

# insights_apply_grants() from 0001_initial, without the column grant on clients that kept
# display_name_enc from the read role. CREATE OR REPLACE keeps the function's privileges.
GRANTS_FN = """
CREATE OR REPLACE FUNCTION insights_apply_grants() RETURNS void
LANGUAGE plpgsql SET search_path = public, pg_temp AS $$
DECLARE
  r record;
  no_read text[] := ARRAY['events_raw','otel_events','ingest_tokens','github_hooks','webhook_deliveries',
                          'users','audit_log','alembic_version'];
BEGIN
  FOR r IN SELECT c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'public' AND c.relkind IN ('r','p','v','m') AND NOT c.relispartition
  LOOP
    IF r.relname = 'audit_log' THEN
      EXECUTE format('GRANT SELECT, INSERT ON %I TO insights_app', r.relname);
    ELSIF r.relkind IN ('r','p') THEN
      EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON %I TO insights_app', r.relname);
    ELSE
      EXECUTE format('GRANT SELECT ON %I TO insights_app', r.relname);
    END IF;
    IF NOT (r.relname = ANY (no_read)) THEN
      EXECUTE format('GRANT SELECT ON %I TO insights_read', r.relname);
    END IF;
  END LOOP;
  -- Read role: users without the encrypted columns.
  REVOKE ALL ON users FROM insights_read;
  GRANT SELECT (id, tenant_id, sso_subject, pseudonym, agent_role, app_roles, roles_synced_at,
                github_login, active, created_at, erased_at) ON users TO insights_read;
  -- Reveal role: the audited name path only (SDD-09 §5.3).
  REVOKE ALL ON users FROM insights_reveal;
  GRANT SELECT (id, display_name_enc, enc_key_id, erased_at) ON users TO insights_reveal;
  GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO insights_app;
  GRANT EXECUTE ON FUNCTION insights_ensure_partition(text, date), insights_drop_partitions_before(text, date),
        insights_partitions_ahead(text), insights_refresh_view(text), insights_purge_audit_log(timestamptz)
        TO insights_app;
  GRANT USAGE ON SCHEMA public TO insights_app, insights_read, insights_reveal;
END $$;
"""


def _exec(sql: str) -> None:
    """Run raw SQL on the migration connection (no placeholder parsing; PL/pgSQL uses %)."""
    cur = op.get_bind().connection.dbapi_connection.cursor()  # type: ignore[union-attr]
    try:
        cur.execute(sql)
    finally:
        cur.close()


def _decrypt_client_names() -> None:
    conn = op.get_bind()
    rows = conn.execute(text("SELECT id::text AS id, display_name_enc FROM clients")).all()
    if not rows:
        return
    from app.config import get_settings
    from app.crypto import decrypt

    # Tests pass their Settings in; a deployment reads them from the environment like the api.
    s = op.get_context().config.attributes.get("settings") or get_settings()
    for r in rows:
        # The key id was never stored with a client name (it is in the audit row only), so the
        # current data key is used, as it was when the name was written.
        name = decrypt(s, bytes(r.display_name_enc), None)
        conn.execute(
            text("UPDATE clients SET name = :n WHERE id = CAST(:i AS uuid)"),
            {"n": name.strip(), "i": r.id},
        )


def upgrade() -> None:
    _exec("ALTER TABLE clients ADD COLUMN name text")
    _decrypt_client_names()
    _exec("ALTER TABLE clients ALTER COLUMN name SET NOT NULL")
    _exec("ALTER TABLE clients DROP COLUMN display_name_enc")
    _exec("ALTER TABLE projects ADD COLUMN name text")
    _exec("ALTER TABLE systems ADD COLUMN name text")
    for table in ("clients", "projects", "systems"):
        _exec(
            f"ALTER TABLE {table} ADD CONSTRAINT {table}_name_check "
            "CHECK (name IS NULL OR (length(name) BETWEEN 1 AND 200 AND name = btrim(name)))"
        )
    _exec("CREATE UNIQUE INDEX clients_name_key ON clients (lower(name))")
    _exec(
        "CREATE UNIQUE INDEX projects_name_key ON projects (client_id, lower(name)) "
        "WHERE name IS NOT NULL"
    )
    _exec(
        "CREATE UNIQUE INDEX systems_name_key ON systems (project_id, lower(name)) "
        "WHERE name IS NOT NULL"
    )
    # clients no longer holds an encrypted column, so the read role may read the whole table.
    _exec(GRANTS_FN)
    _exec("SELECT insights_apply_grants()")


def downgrade() -> None:
    raise RuntimeError("Migrations are forward-only (SDD-08 §11.1).")
