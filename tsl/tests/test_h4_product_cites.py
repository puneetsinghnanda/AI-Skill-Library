"""H4 invented values: a value quoted from a cited product line is not invented (change-plan rule 11)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from tsl.harness.citations import Cite
from tsl.harness.gates import GateResult, _invented_values

PINNED = "import x\nconst PAGE = 20; // 20 items per page\n"


class _Resolver:
    """Stands in for citations.Resolver: product files at the pinned SHA."""

    def __init__(self, files: dict[tuple[str, str], str]) -> None:
        self.files = files

    def read(self, c: Cite) -> tuple[str | None, str | None]:
        text = self.files.get((str(c.repo), c.path))
        return (text, None) if text is not None else (None, "path not found")


def _check(
    tmp_path: Path,
    cites: list[Any],
    req_cites: list[Any] | None = None,
    resolver: Any = "pinned",
) -> GateResult:
    clone = tmp_path / "web"
    (clone / "src").mkdir(parents=True, exist_ok=True)
    # The working tree says 25; only the pinned commit says 20.
    (clone / "src/List.tsx").write_text("import x\nconst PAGE = 25; // 25 items per page\n")
    ac: dict[str, Any] = {
        "id": "AC-1",
        "reqs": ["REQ-1"],
        "text": "Given the list, then it shows 20 items per page",
        "cites": cites,
    }
    req = {"id": "REQ-1", "cites": req_cites or ["context/ticket.md#scope"]}
    if resolver == "pinned":
        resolver = _Resolver({("web", "src/List.tsx"): PINNED})
    ci: Any = SimpleNamespace(
        root=tmp_path,
        expected_inputs=[],
        repos={"web"},
        clones={"web": clone},
        resolver=resolver,
        art=SimpleNamespace(
            front={"acceptance_criteria": [ac], "requirements": [req], "assumed": []}
        ),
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


def test_cite_object_uses_its_ref(tmp_path: Path) -> None:
    cite = {"ref": "web:src/List.tsx#L2", "quote": "20 items per page"}
    assert _check(tmp_path, [cite]).status == "pass"


def test_cite_on_the_traced_requirement_counts(tmp_path: Path) -> None:
    assert _check(tmp_path, [], req_cites=["web:src/List.tsx#L2"]).status == "pass"


def test_lines_are_read_at_the_pinned_sha_not_the_working_tree(tmp_path: Path) -> None:
    # The working tree says 25: a 25 quoted from it is not at the pin.
    g = _check(tmp_path, ["web:src/List.tsx#L2"], resolver=_Resolver({}))
    assert g.status == "fail" and g.codes == ["E-H4-04"]
    # Without a resolver (eval, CI) the product line never counts, checked out or not.
    g = _check(tmp_path, ["web:src/List.tsx#L2"], resolver=None)
    assert g.status == "fail" and g.codes == ["E-H4-04"]
