"""PR body Tests section: which test covers which AC, and what the verifier ran (PR quality)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from tsl.services import pr, pr_body

RUN = "run_01ABCDEFGHJKMNPQRSTVWXYZ12"
ART = f"artifacts/T-1/{RUN}"

# The current unit-test layout: a `path` line, then one bullet per test naming `S-n ACm`.
UT_STORIES = """---
schema: ut.v1
---
# Unit tests: T-1

## Summary
- Two files.

## Tests
`api/test/fee.test.ts` (Vitest, own database):
- T-1 REQ-1/REQ-2: returns each doctor's own fee. Two doctors with
  different values, so a swapped field fails. Covers S-1 AC1, S-1 AC2.
- T-1 REQ-3: an unknown appointment is still 404.

`web/src/__tests__/Page.test.tsx` (Vitest, jsdom):
- T-1 REQ-4: a fee of 15000050 paise shows "₹1,50,000.50" | pipe. Covers S-1 AC3.
- T-1 REQ-1: the fee row follows Doctor @eng-4f2a <b>x</b>. Covers S-1 AC1.

## Known
- none

## Unknown
- S-2 AC1: needs a browser print dialog, not reachable from jsdom.
"""

# The change-plan layout (#91): ids are `AC-n`.
UT_PLAN = """---
schema: ut.v1
---
# Unit tests: T-1

## Tests
`api/test/a.test.ts`:
- REQ-1: counts per status. Covers AC-1.
- REQ-2: zero counts shown. Covers AC-2, AC-10.
"""

# An older layout: a path bullet with nested tests that name REQs only.
UT_NESTED_REQ = """---
schema: ut.v1
---
# Unit tests: T-1

## Tests
- api/test/b.test.ts (new):
  - last visit is the latest Completed one (REQ-2); the later of two (REQ-4).
  - null with only Cancelled ones (REQ-5).
- web/src/__tests__/format.test.ts (extended): shows "10 Mar 2026" (REQ-3).
"""


def _checks(
    steps: list[dict[str, Any]], local: bool = False, files: list[str] | None = None
) -> str:
    profile = "node-22@1"
    digest = (
        "sha256:" + hashlib.sha256(f"local:{profile}".encode()).hexdigest()
        if local
        else "sha256:" + "b" * 64
    )
    return json.dumps(
        {
            "gates": [{"id": "H3", "status": "pass"}],
            "verifier": {"profile": profile, "image_digest": digest, "steps": steps},
            "product_changes": [{"repo": "shop", "files": files or ["api/test/fee.test.ts"]}],
        }
    )


PASSING: list[dict[str, Any]] = [
    {"name": "build", "status": "pass", "duration_ms": 9000},
    {"name": "test", "status": "pass", "duration_ms": 27706},
    {"name": "lint", "status": "pass"},
    {"name": "sast", "status": "pass"},
    {"name": "secrets", "status": "pass"},
]


def _write(root: Path, ut: str | None, checks: str | None) -> str:
    (root / ART).mkdir(parents=True, exist_ok=True)
    if ut is not None:
        (root / ART / "ut.md").write_text(ut, encoding="utf-8")
    if checks is not None:
        (root / ART / "ut.checks.json").write_text(checks, encoding="utf-8")
    return f"{ART}/ut.md"


def _table(lines: list[str]) -> dict[str, str]:
    rows = [x for x in lines if x.startswith("| ") and not x.startswith("| AC ")]
    return {r.split(" | ")[0][2:]: r.split(" | ", 1)[1] for r in rows if " | " in r}


def test_each_ac_lists_the_tests_that_cover_it(tmp_path: Path) -> None:
    rel = _write(tmp_path, UT_STORIES, _checks(PASSING))
    out = pr_body.test_results(tmp_path, rel)
    assert out[0] == (
        "- **Verifier** (`node-22@1`, in Docker): "
        "build ✔ · tests ✔ (28 s) · lint ✔ · SAST ✔ · secrets ✔"
    )
    assert "- **Files changed by the unit-test step:** `api/test/fee.test.ts`" in out
    assert (
        "- **Acceptance criteria:** 3 covered by a test, ⚠ 1 not unit-tested (reason below)" in out
    )
    t = _table(out)
    assert list(t) == ["S-1 AC1", "S-1 AC2", "S-1 AC3", "S-2 AC1"]
    # A wrapped bullet is one test; its ids are dropped from the cell; the file says API or Web.
    assert t["S-1 AC1"].startswith("API: returns each doctor's own fee. Two doctors with different")
    assert " · Web: the fee row follows Doctor" in t["S-1 AC1"]
    assert t["S-2 AC1"].startswith("⚠ not unit-tested: needs a browser print dialog")
    # Every test line, ids included, is in the collapsed list.
    assert "<details><summary>All 4 test lines</summary>" in out


def test_model_text_cannot_break_the_table_or_mention_anyone(tmp_path: Path) -> None:
    rel = _write(tmp_path, UT_STORIES, _checks(PASSING))
    text = "\n".join(pr_body.test_results(tmp_path, rel))
    assert "\\| pipe" in text  # a | in a test line is escaped, so the row keeps two cells
    assert "@​eng-4f2a" in text and "@eng-4f2a" not in text
    assert "<b>" not in text


def test_change_plan_ids(tmp_path: Path) -> None:
    rel = _write(tmp_path, UT_PLAN, _checks(PASSING))
    t = _table(pr_body.test_results(tmp_path, rel))
    assert list(t) == ["AC-1", "AC-2", "AC-10"]  # numeric order; AC-1 is not read inside AC-10
    assert t["AC-1"] == "API: counts per status. |"


def test_older_artifacts_fall_back_to_requirements(tmp_path: Path) -> None:
    rel = _write(tmp_path, UT_NESTED_REQ, _checks(PASSING))
    out = pr_body.test_results(tmp_path, rel)
    assert "- **Requirements:** 4 named by a test (no AC ids on the test lines)" in out
    assert "| Requirement | Covered by |" in out
    rows = [x for x in out if x.startswith("| REQ-")]
    assert [r.split(" |")[0][2:] for r in rows] == ["REQ-2", "REQ-3", "REQ-4", "REQ-5"]
    # The nested tests belong to their file; an inline "path (extended): text" is its own file.
    assert any(r.startswith("| REQ-2 | API: last visit") for r in rows)
    assert any(r.startswith("| REQ-3 | Web: shows") for r in rows)


def test_a_failed_step_is_flagged_first(tmp_path: Path) -> None:
    steps = [dict(s) for s in PASSING]
    steps[1]["status"] = "fail"
    rel = _write(tmp_path, UT_STORIES, _checks(steps))
    first = pr_body.test_results(tmp_path, rel)[0]
    assert first.startswith("- ✖ **Verifier failed**") and "tests ✖" in first


def test_local_checks_are_named(tmp_path: Path) -> None:
    rel = _write(tmp_path, UT_STORIES, _checks(PASSING, local=True))
    assert "on the engineer’s machine" in pr_body.test_results(tmp_path, rel)[0]


def test_missing_or_broken_files_never_stop_the_pr(tmp_path: Path) -> None:
    assert pr_body.test_results(tmp_path, None) == []
    missing = pr_body.test_results(tmp_path, f"{ART}/ut.md")
    assert missing == [f"- Test results not available: {ART}/ut.md is missing"]
    rel = _write(tmp_path, UT_STORIES, None)
    assert pr_body.test_results(tmp_path, rel)[0] == "- **Verifier:** no result recorded"
    rel = _write(tmp_path, UT_STORIES, "{not json")
    assert pr_body.test_results(tmp_path, rel)[0].startswith("- Test results not available (")


def _ctx(root: Path) -> Any:
    comp = SimpleNamespace(root=root, path=lambda rel: root / rel)
    state = {"ticket": "T-1", "workflow": "feature", "pack": {}, "gates": []}
    return SimpleNamespace(state=state, run_id=RUN, comp=comp)


def _row(step: str, skill: str) -> dict[str, Any]:
    return {
        "step": step,
        "skill": skill,
        "outcome": "PASS",
        "band": "High",
        "record": "r",
        "kept": [],
        "artifact": f"{ART}/{step}.md",
    }


def test_body_shows_tests_before_the_checklist(tmp_path: Path) -> None:
    _write(tmp_path, UT_STORIES, _checks(PASSING))
    rows = [_row("impl", "implement@1"), _row("ut", "unit-test@1.5.0")]
    out = pr.body(_ctx(tmp_path), rows, "High", "shop")
    heads = [x for x in out.splitlines() if x.startswith("### ")]
    assert heads[:4] == [
        "### What changed",
        "### Findings for the reviewer (not blocking)",
        "### Tests",
        "### Reviewer checklist",
    ]
    # A run without a unit-test step has no Tests section.
    out = pr.body(_ctx(tmp_path), [_row("impl", "implement@1")], "High", "shop")
    assert "### Tests" not in out


def test_verifier_results_must_match_the_signed_record(tmp_path: Path) -> None:
    rel = _write(tmp_path, UT_STORIES, _checks(PASSING))
    good = hashlib.sha256((tmp_path / ART / "ut.checks.json").read_bytes()).hexdigest()
    assert pr_body.test_results(tmp_path, rel, good)[0].startswith("- **Verifier** (")
    # Edited after the decision: no marks from it, a warning instead; the AC table still shows.
    out = pr_body.test_results(tmp_path, rel, "0" * 64)
    assert out[0].startswith("- ✖ **Verifier results do not match the signed record**")
    assert not any("✔" in x for x in out)
    assert not any(x.startswith("- **Files changed") for x in out)
    assert "| S-1 AC3 |" in "\n".join(out)


def test_a_skipped_step_reads_skipped(tmp_path: Path) -> None:
    steps = [dict(s) for s in PASSING]
    steps[3]["status"] = "skip"
    rel = _write(tmp_path, UT_STORIES, _checks(steps))
    first = pr_body.test_results(tmp_path, rel)[0]
    assert "SAST skipped" in first and "failed" not in first


def test_covers_clause_and_file_labels(tmp_path: Path) -> None:
    ut = """---
schema: ut.v1
---
## Tests
Tests in the API suite:
- fee shows ₹500.00. Covers S-1 AC4 (₹5.00 edge).
"""
    rel = _write(tmp_path, ut, _checks(PASSING))
    t = _table(pr_body.test_results(tmp_path, rel))
    assert t["S-1 AC4"] == "Test: fee shows ₹500.00. |"


# --- review of #93 (Gaurav) ---------------------------------------------------------------------


def _multi(files: dict[str, list[str]]) -> str:
    d = json.loads(_checks(PASSING))
    d["product_changes"] = [{"repo": r, "files": fs} for r, fs in files.items()]
    return json.dumps(d)


def test_each_repo_gets_its_own_files_and_no_other_repos_verifier(tmp_path: Path) -> None:
    rel = _write(
        tmp_path, UT_STORIES, _multi({"api": ["api/test/a.test.ts"], "web": ["w.test.ts"]})
    )
    out = pr_body.test_results(tmp_path, rel, None, "api")
    assert out[0].startswith("- **Verifier:** ✔ over the run's 2 repos (H3)")
    assert not any("✔ ·" in x for x in out)  # no per-step line from another repo's result
    assert "- **Files changed by the unit-test step:** `api/test/a.test.ts`" in out
    assert any(x.startswith("- **Acceptance criteria (whole run, all repos):**") for x in out)
    one = _write(tmp_path, UT_STORIES, _multi({"api": ["api/test/a.test.ts"]}))
    assert pr_body.test_results(tmp_path, one, None, "web")[0] == (
        "- **Verifier:** the unit-test step changed nothing in this repo"
    )
    assert pr_body.test_results(tmp_path, one, None, "api")[0].startswith("- **Verifier** (")


def test_a_file_name_cannot_mention_anyone(tmp_path: Path) -> None:
    ut = "---\nschema: ut.v1\n---\n## Tests\n`@octocat.ts` (new):\n- does x. Covers S-1 AC1.\n"
    rel = _write(tmp_path, ut, _checks(PASSING))
    text = "\n".join(pr_body.test_results(tmp_path, rel))
    assert "@octocat" not in text and "@​octocat" in text


def test_a_failed_unlabelled_step_is_shown(tmp_path: Path) -> None:
    steps = [*PASSING, {"name": "coverage", "status": "fail"}]
    rel = _write(tmp_path, UT_STORIES, _checks(steps))
    first = pr_body.test_results(tmp_path, rel)[0]
    assert first.startswith("- ✖ **Verifier failed**") and "coverage ✖" in first
    other = [*PASSING, {"name": "prepare", "status": "fail"}]  # never shown: not a failure here
    rel = _write(tmp_path, UT_STORIES, _checks(other))
    assert pr_body.test_results(tmp_path, rel)[0].startswith("- **Verifier** (")


def test_sub_bullets_of_a_test_stay_with_it(tmp_path: Path) -> None:
    ut = """---
schema: ut.v1
---
## Tests
`api/test/fee.test.ts`:
- returns each fee. Covers S-1 AC1.
  - two doctors with different values
- unknown id is 404. Covers S-1 AC2.
"""
    rel = _write(tmp_path, ut, _checks(PASSING))
    t = _table(pr_body.test_results(tmp_path, rel))
    assert list(t) == ["S-1 AC1", "S-1 AC2"]
    assert t["S-1 AC1"].startswith("API: returns each fee.")
    assert t["S-1 AC2"].startswith("API: unknown id is 404")


def test_shorthand_ac_lists(tmp_path: Path) -> None:
    ut = """---
schema: ut.v1
---
## Tests
`api/test/a.test.ts`:
- a. Covers S-1 AC1, AC2.
- b. Covers S-2 AC1/AC3 and AC4, S-3 AC1.
"""
    rel = _write(tmp_path, ut, _checks(PASSING))
    t = _table(pr_body.test_results(tmp_path, rel))
    assert list(t) == ["S-1 AC1", "S-1 AC2", "S-2 AC1", "S-2 AC3", "S-2 AC4", "S-3 AC1"]


def test_an_unindented_wrapped_line_is_kept(tmp_path: Path) -> None:
    ut = """---
schema: ut.v1
---
## Tests
`api/test/a.test.ts`:
- returns each doctor's own fee. Two doctors with
different values. Covers S-1 AC1.
"""
    rel = _write(tmp_path, ut, _checks(PASSING))
    assert "S-1 AC1" in _table(pr_body.test_results(tmp_path, rel))


def test_a_removed_checks_file_is_flagged(tmp_path: Path) -> None:
    rel = _write(tmp_path, UT_STORIES, None)
    out = pr_body.test_results(tmp_path, rel, "0" * 64)
    assert out[0].startswith("- ✖ **Verifier results do not match the signed record**")


def test_a_bullet_under_a_path_is_not_a_file(tmp_path: Path) -> None:
    ut = """---
schema: ut.v1
---
## Tests
`api/test/a.test.ts`:
- fee.total: sums line items. Covers S-1 AC1.
"""
    rel = _write(tmp_path, ut, _checks(PASSING))
    assert _table(pr_body.test_results(tmp_path, rel))["S-1 AC1"].startswith("API: fee.total: sums")


def test_the_section_stays_under_the_size_cap(tmp_path: Path) -> None:
    long = "&" * 300  # each & is escaped to &amp;: the worst case for the body's size
    # Ten stories, each AC covered by six long tests: 30 rows of three long cells each.
    tests = "\n".join(
        f"- test {n} {long}. Covers S-{n % 10 + 1} AC1, AC2, AC3." for n in range(1, 61)
    )
    ut = f"---\nschema: ut.v1\n---\n## Tests\n`api/test/big.test.ts`:\n{tests}\n"
    rel = _write(tmp_path, ut, _checks(PASSING))
    out = pr_body.test_results(tmp_path, rel)
    assert sum(len(x) + 1 for x in out) <= pr_body.MAX_SECTION_CHARS
    assert f"- All 60 test lines: see {rel}" in out  # the collapsed list goes first
    assert "| AC | Covered by |" in out and "|---|---|" in out
    assert "| S-1 AC1 |" in "\n".join(out)  # the first rows are kept
    assert any(x.startswith("| … | and ") and x.endswith(f" more rows in {rel} |") for x in out)
    # A normal section is unchanged.
    small = _write(tmp_path, UT_STORIES, _checks(PASSING))
    assert "</details>" in pr_body.test_results(tmp_path, small)


def test_capped_pointers_keep_the_full_counts(tmp_path: Path) -> None:
    long = "&" * 300
    # 100 tests over 60 stories: 180 ACs, of which the table shows 30 before the cap.
    tests = "\n".join(
        f"- test {n} {long}. Covers S-{n % 60 + 1} AC1, AC2, AC3." for n in range(1, 101)
    )
    ut = f"---\nschema: ut.v1\n---\n## Tests\n`api/test/big.test.ts`:\n{tests}\n"
    rel = _write(tmp_path, ut, _checks(PASSING))
    out = pr_body.test_results(tmp_path, rel)
    assert f"- All 100 test lines: see {rel}" in out
    shown = sum(1 for x in out if x.startswith("| S-"))
    more = next(x for x in out if x.startswith("| … | and "))
    assert more == f"| … | and {180 - shown} more rows in {rel} |"


def test_a_path_bullet_with_its_own_test_and_sub_bullets(tmp_path: Path) -> None:
    ut = """---
schema: ut.v1
---
## Tests
- api/test/x.test.ts (new): unknown id is 404. Covers S-1 AC2.
  - returns the fee. Covers S-1 AC1.
- web/src/__tests__/P.test.tsx (extended):
  - shows the fee. Covers S-1 AC3.
"""
    rel = _write(tmp_path, ut, _checks(PASSING))
    t = _table(pr_body.test_results(tmp_path, rel))
    assert list(t) == ["S-1 AC1", "S-1 AC2", "S-1 AC3"]
    assert t["S-1 AC2"].startswith("API: unknown id is 404")
    assert t["S-1 AC3"].startswith("Web: shows the fee")


def test_a_path_bullets_own_req_only_test_is_kept(tmp_path: Path) -> None:
    ut = """---
schema: ut.v1
---
## Tests
- api/test/x.test.ts (new): 404 for an unknown id (REQ-3).
  - returns the fee (REQ-1).
- api/test/y.test.ts (Vitest, own database):
  - lists them (REQ-2).
"""
    rel = _write(tmp_path, ut, _checks(PASSING))
    out = pr_body.test_results(tmp_path, rel)
    assert [x.split(" |")[0][2:] for x in out if x.startswith("| REQ-")] == [
        "REQ-1",
        "REQ-2",
        "REQ-3",
    ]
    assert "<details><summary>All 3 test lines</summary>" in out  # the file note is not a test


def test_a_dash_path_bullet_with_its_own_test_and_sub_bullets(tmp_path: Path) -> None:
    ut = """---
schema: ut.v1
---
## Tests
- api/test/x.test.ts — 404 for an unknown id. Covers S-1 AC2.
  - returns the fee. Covers S-1 AC1.
"""
    rel = _write(tmp_path, ut, _checks(PASSING))
    assert list(_table(pr_body.test_results(tmp_path, rel))) == ["S-1 AC1", "S-1 AC2"]
