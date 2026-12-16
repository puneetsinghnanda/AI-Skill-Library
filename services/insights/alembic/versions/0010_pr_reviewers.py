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
  them back on a re-request).

user_id links the reviewer to the portal user with the same GitHub id (users.sso_subject);
sign-in links rows written before the user existed. Erasing that user clears `login`.
pull_requests.reviewers_tracked is false for PRs reviewed before this migration: their
reviewers were never stored.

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
    _exec("CREATE INDEX ON pr_reviewers (github_id)")  # sign-in links rows to the new user
    _exec("CREATE INDEX ON pr_reviewers (user_id)")  # erasure
    _exec("ALTER TABLE pull_requests ADD COLUMN reviewers_snapshot_at timestamptz")
    _exec("ALTER TABLE pull_requests ADD COLUMN reviewers_tracked boolean NOT NULL DEFAULT true")
    _exec("UPDATE pull_requests SET reviewers_tracked = false WHERE review_count > 0")
    _exec("SELECT insights_apply_grants()")


def downgrade() -> None:
    raise RuntimeError("Migrations are forward-only (SDD-08 §11.1).")
