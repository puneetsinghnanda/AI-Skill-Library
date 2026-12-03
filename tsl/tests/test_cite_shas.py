"""verification.v1 cite_shas holds only what its schema allows (PR #87 review).

The citation resolver also takes the artifact's own `pack_sha`, which the model writes and only
H1 checks. A short or malformed value there must not make the signed record fail its schema,
which stopped tsl decide with E-INT-01 where H1 already sends the step back.
"""

from __future__ import annotations

from tsl.harness.decide_service import recordable_shas
from tsl.schemas.registry import errors

SHA = "86f7e437faa5a7fce15d1ddcb9eaeaea377667b8"


def test_only_known_repo_names_with_full_shas_are_recorded() -> None:
    shas = {
        "orders-api": SHA,
        "web": "abc1234",  # short sha the model wrote into pack_sha
        "Orders_API": SHA,  # not a repo name
        "docs": SHA.upper(),
    }
    assert recordable_shas(shas) == {"orders-api": SHA}
    assert recordable_shas(None) == {} and recordable_shas({}) == {}


def test_what_is_recorded_always_passes_the_schema() -> None:
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "schemas/fixtures/verification.v1/valid"
    rec = json.loads((root / "pass-with-findings.json").read_text(encoding="utf-8"))
    rec["cite_shas"] = recordable_shas({"orders-api": SHA, "web": "abc1234", "X": "y"})
    assert errors("verification.v1", rec) == []
    rec["cite_shas"] = {"web": "abc1234"}
    assert errors("verification.v1", rec) != []
