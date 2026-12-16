"""0010_pr_reviewers: who is asked to review a run's PR and how each reviewer decided.

pull_requests keeps only counters (review_count, changes_requested). The run detail screen
shows the reviewers and approvers by name, so each reviewer gets a row per PR, keyed by the
GitHub numeric user id (logins can be renamed and reused; `login` is for display only).

Two facts per reviewer, kept apart:
- review_state / submitted_at: the reviewer's last review. GitHub does not order deliveries: the
  newest review wins, a comment never replaces an approval, change request or dismissal, and a
  dismissal wins over the review it dismisses (webhooks_github.REVIEWER_APPLIES).
- requested: whether the reviewer is in the PR's requested_reviewers list. Every pull_request*
  payload carries that list and the PR's updated_at; the newest list (pull_requests.
  reviewers_snapshot_at) replaces the flags, so a request that arrived before `opened`, or a
  removal before its request, ends right. The reviewer is waiting when requested and the list
  is newer than their last review (GitHub drops a reviewer from the list on review and adds
  them back on a re-request). GitHub stamps whole seconds: a list from the same second as the
  stored one only adds reviewers. A review request delivered before the PR row exists keeps its
  list in pr_review_lists_pending until `opened` stores the row (retention drops it after 2
  days).

user_id links the reviewer to the portal user with the same GitHub id (users.sso_subject);
sign-in links rows written before the user existed. users.github_id keeps the id of a GitHub
user (set at sign-in), so erasing that user clears `login` on every row with their id, also a
row a webhook stored, unlinked, while their first sign-in was still open.

`login` is a name: the read role gets every pr_reviewers column but `login` (column grants, as
for users), and the reveal role reads `login` on the audited name path only (SDD-09 §5.3).
pull_requests.reviewers_tracked is false for PRs stored before this migration: their reviewers
were never stored. The first requested_reviewers list applied to such a PR sets it back to true
when the PR had no reviews before (the list is then complete).

Rows go with their PR (ON DELETE CASCADE), so run retention needs no change.

Revision ID: 0010_pr_reviewers
Revises: 0009_entity_names
"""

from __future__ import annotations

from alembic import op

revision = "0010_pr_reviewers"
down_revision = "0009_entity_names"
branch_labels = None
depends_on = None


# insights_apply_grants() from 0009, plus the column grants on pr_reviewers.
# CREATE OR REPLACE keeps the function's privileges.
GRANTS_FN = """
CREATE OR REPLACE FUNCTION insights_apply_grants() RETURNS void
LANGUAGE plpgsql SET search_path = public, pg_temp AS $$
DECLARE
  r record;
  no_read text[] := ARRAY['events_raw','otel_events','ingest_tokens','github_hooks','webhook_deliveries',
                          'users','audit_log','alembic_version','pr_reviewers',
                          'pr_review_lists_pending'];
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
  -- Read role: PR reviewers without the GitHub login (a name).
  REVOKE ALL ON pr_reviewers FROM insights_read;
  GRANT SELECT (pr_id, github_id, user_id, review_state, submitted_at, requested, updated_at)
    ON pr_reviewers TO insights_read;
  -- Reveal role: the audited name path only (SDD-09 §5.3).
  REVOKE ALL ON users FROM insights_reveal;
  GRANT SELECT (id, display_name_enc, enc_key_id, erased_at) ON users TO insights_reveal;
  REVOKE ALL ON pr_reviewers FROM insights_reveal;
  GRANT SELECT (pr_id, github_id, user_id, login) ON pr_reviewers TO insights_reveal;
  GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO insights_app;
  GRANT EXECUTE ON FUNCTION insights_ensure_partition(text, date), insights_drop_partitions_before(text, date),
        insights_partitions_ahead(text), insights_refresh_view(text), insights_purge_audit_log(timestamptz)
        TO insights_app;
  GRANT USAGE ON SCHEMA public TO insights_app, insights_read, insights_reveal;
END $$;
"""


def _exec(sql: str) -> None:
    cur = op.get_bind().connection.dbapi_connection.cursor()  # type: ignore[union-attr]
    try:
        cur.execute(sql)
    finally:
        cur.close()


def upgrade() -> None:
    _exec(
        "CREATE TABLE pr_reviewers ("
        "pr_id uuid NOT NULL REFERENCES pull_requests ON DELETE CASCADE, "
        "github_id bigint NOT NULL, "
        "login text CHECK (char_length(login) BETWEEN 1 AND 39), "  # NULL once erased
        "user_id uuid REFERENCES users, "
        "review_state text CHECK (review_state IN "
        "('approved', 'changes_requested', 'commented', 'dismissed')), "
        "submitted_at timestamptz, "
        "requested boolean NOT NULL DEFAULT false, "
        "updated_at timestamptz NOT NULL DEFAULT now(), "
        "PRIMARY KEY (pr_id, github_id))"
    )
    # Lists from review requests delivered before the PR row exists; logins are names, so the
    # read role has no access (no_read in insights_apply_grants).
    _exec(
        "CREATE TABLE pr_review_lists_pending ("
        "github_full_name text NOT NULL, number int NOT NULL, "
        "listed_at timestamptz NOT NULL, people jsonb NOT NULL, "
        "received_at timestamptz NOT NULL DEFAULT now(), "
        "PRIMARY KEY (github_full_name, number))"
    )
    _exec("CREATE INDEX ON pr_review_lists_pending (received_at)")  # retention
    _exec("CREATE INDEX ON pr_reviewers (github_id)")  # sign-in links rows to the new user
    _exec("CREATE INDEX ON pr_reviewers (user_id)")  # erasure
    _exec("ALTER TABLE pull_requests ADD COLUMN reviewers_snapshot_at timestamptz")
    _exec("ALTER TABLE pull_requests ADD COLUMN reviewers_tracked boolean NOT NULL DEFAULT true")
    # No PR stored so far had its reviewers recorded. The first requested_reviewers list
    # applied to one makes it recorded again, unless it already had reviews (they are missing).
    _exec("UPDATE pull_requests SET reviewers_tracked = false")
    # The GitHub numeric id of a user who signed in with GitHub (erasure finds their reviewer
    # rows by it). Not granted to the read role.
    _exec("ALTER TABLE users ADD COLUMN github_id bigint UNIQUE")
    _exec(GRANTS_FN)
    _exec("SELECT insights_apply_grants()")


def downgrade() -> None:
    raise RuntimeError("Migrations are forward-only (SDD-08 §11.1).")
