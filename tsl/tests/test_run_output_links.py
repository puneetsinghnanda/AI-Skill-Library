"""Run output: PR links in the final line, and the security-review summary."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from tsl.orchestrator.loop import _Loop


def _loop(root: Path) -> _Loop:
    obj = _Loop.__new__(_Loop)
    obj.comp = SimpleNamespace(root=root)  # type: ignore[assignment]
    return obj


def test_secure_review_summary(tmp_path: Path) -> None:
    (tmp_path / "secrev.md").write_text(
        "---\nschema: secure-review.v1\nfindings:\n"
        "  - {id: F-1, severity: minor}\n  - {id: F-2, severity: major}\n"
        "scans:\n  - {kind: sast, report_sha256: a}\n  - {kind: secrets, report_sha256: b}\n---\nbody\n",
        encoding="utf-8",
    )
    out = _loop(tmp_path)._review_summary("secrev.md")
    assert out == " · 2 security finding(s) (1 minor, 1 major) · scans run: sast, secrets"


def test_other_artifacts_get_no_summary(tmp_path: Path) -> None:
    (tmp_path / "plan.md").write_text("---\nschema: change-plan.v1\n---\nx\n", encoding="utf-8")
    assert _loop(tmp_path)._review_summary("plan.md") == ""
