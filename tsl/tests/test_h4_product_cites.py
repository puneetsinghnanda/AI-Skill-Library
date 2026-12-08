"""H4 invented values: a value quoted from a cited product line is not invented (change-plan rule 11)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from tsl.harness.gates import GateResult, _invented_values


def _check(tmp_path: Path, cites: list[str]) -> GateResult:
    clone = tmp_path / "web"
    (clone / "src").mkdir(parents=True, exist_ok=True)
    (clone / "src/List.tsx").write_text("import x\nconst PAGE = 20; // 20 items per page\n")
    (tmp_path / "secret.txt").write_text("20 items per page\n")
    ac: dict[str, Any] = {
        "id": "AC-1",
        "text": "Given the list, then it shows 20 items per page",
        "cites": cites,
    }
    ci: Any = SimpleNamespace(
        root=tmp_path,
        expected_inputs=[],
        clones={"web": clone},
        art=SimpleNamespace(front={"acceptance_criteria": [ac], "assumed": []}),
    )
    g = GateResult("H4")
    _invented_values(ci, g, ["acceptance_criteria[].text"])  # the change-plan.v1 field
    return g


def test_value_on_the_cited_product_line_passes(tmp_path: Path) -> None:
    assert _check(tmp_path, ["web:src/List.tsx#L2"]).status == "pass"
    assert _check(tmp_path, ["web:src/List.tsx#L1-L2"]).status == "pass"


def test_value_not_on_the_cited_line_still_fails(tmp_path: Path) -> None:
    for cites in ([], ["web:src/List.tsx#L1"], ["other:src/List.tsx#L2"], ["web:../secret.txt#L1"]):
        g = _check(tmp_path, cites)
        assert g.status == "fail" and g.codes == ["E-H4-04"], cites
