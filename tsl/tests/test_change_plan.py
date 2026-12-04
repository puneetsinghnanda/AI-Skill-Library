"""change-plan: the merged planning step of brownfield-small (checks, schema, PR body)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml

from tsl.core.jsonio import read_yaml
from tsl.harness.skillchecks import CheckEnv, run_declared, validate_declared
from tsl.schemas.registry import errors as schema_errors

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "plugins" / "truminds" / "skills" / "change-plan"
FIXTURE = ROOT / "schemas" / "fixtures" / "change-plan.v1" / "valid" / "full.yaml"
KIND_CHECKS = [
    "change-plan.ac-format",
    "change-plan.ac-ids",
    "change-plan.component-ids",
    "change-plan.endpoint-ids",
    "change-plan.req-has-ac",
    "change-plan.ac-served",
    "change-plan.req-served",
    "change-plan.endpoint-component",
    "change-plan.claims-cited",
]


def _front() -> dict[str, Any]:
    return copy.deepcopy(yaml.safe_load(FIXTURE.read_text(encoding="utf-8")))


def _run(front: dict[str, Any], check_id: str) -> Any:
    doc = dict(read_yaml(SKILL / "checks.yaml"))
    doc["checks"] = [c for c in doc["checks"] if c["id"] == check_id]
    env = CheckEnv(front, "", ROOT, [], {}, {}, frozenset())
    [out] = run_declared(env, doc)
    return out


def test_fixture_is_schema_valid() -> None:
    assert not schema_errors("change-plan.v1", _front())


def test_checks_yaml_is_valid_and_declares_the_ported_checks() -> None:
    doc = dict(read_yaml(SKILL / "checks.yaml"))
    assert (
        validate_declared(doc, {i["name"] for i in read_yaml(SKILL / "skill.yaml")["inputs"]}) == []
    )
    ids = {c["id"] for c in doc["checks"]}
    assert {f"CP-C{n:02d}" for n in range(1, 15)} <= ids
    # RR-C13 and DS-C02 are merged: exactly one answers.logged check.
    assert sum(1 for c in doc["checks"] if c.get("uses") == "answers.logged") == 1


@pytest.mark.parametrize("check_id", KIND_CHECKS)
def test_valid_plan_passes_kind_checks(check_id: str) -> None:
    out = _run(_front(), check_id)
    assert out.status == "pass", out.detail


def test_known_req_without_ac_fails() -> None:
    f = _front()
    f["acceptance_criteria"] = [a for a in f["acceptance_criteria"] if "REQ-2" not in a["reqs"]]
    assert _run(f, "change-plan.req-has-ac").status == "fail"


def test_unknown_req_needs_no_ac() -> None:
    f = _front()
    f["requirements"][1]["status"] = "unknown"
    f["acceptance_criteria"] = [a for a in f["acceptance_criteria"] if "REQ-2" not in a["reqs"]]
    assert _run(f, "change-plan.req-has-ac").status == "pass"


def test_ac_not_served_by_a_component_fails() -> None:
    f = _front()
    f["components"][0]["serves"] = ["REQ-1", "REQ-2", "AC-1"]
    out = _run(f, "change-plan.ac-served")
    assert out.status == "fail" and "AC-2" in out.detail


def test_req_not_served_by_a_component_fails() -> None:
    f = _front()
    f["components"][0]["serves"] = ["REQ-1", "AC-1", "AC-2"]
    assert _run(f, "change-plan.req-served").status == "fail"


def test_endpoint_naming_a_missing_component_fails() -> None:
    f = _front()
    f["endpoints"][0]["component"] = "CO-9"
    assert _run(f, "change-plan.endpoint-component").status == "fail"


def test_ac_must_be_given_when_then() -> None:
    f = _front()
    f["acceptance_criteria"][0]["text"] = "The row shows the date."
    assert _run(f, "change-plan.ac-format").status == "fail"


def test_contract_stated_requires_fields_on_changed_endpoint() -> None:
    f = _front()
    assert _run(f, "CP-C14").status == "pass"
    f["endpoints"][0]["fields"] = []
    assert _run(f, "CP-C14").status == "fail"


def test_pr_body_reads_endpoints_from_the_plan(tmp_path: Path) -> None:
    from tsl.services import pr_body as pb

    plan = tmp_path / "plan.md"
    plan.write_text(
        "---\nschema: change-plan.v1\n---\n# Change plan: T-1\n## Components\n- CO-1 Orders — changed\n\n"
        "Endpoints:\n- GET /api/orders — changed\n\n## Known\nx\n",
        encoding="utf-8",
    )
    lines = pb.what_changed(tmp_path, None, "plan.md")
    assert any("GET /api/orders" in x for x in lines)


def test_status_values_reads_the_plans_own_requirements(tmp_path: Path) -> None:
    (tmp_path / "context").mkdir()
    (tmp_path / "context/data-model.md").write_text(
        "# Data model\n\n## Vehicles\nVehicle status is one of Active, Workshop or Retired.\n",
        encoding="utf-8",
    )
    f = _front()
    f["requirements"] = [
        {"id": "REQ-1", "title": "t", "type": "functional", "status": "known",
         "statement": "Only Active vehicles are exported.", "cites": ["x#L1"]}
    ]  # fmt: skip
    ac = {"id": "AC-1", "reqs": ["REQ-1"], "cites": ["x#L1"]}
    f["acceptance_criteria"] = [
        {**ac, "text": "Given an Active vehicle, when exported, then it is listed."}
    ]
    doc = dict(read_yaml(SKILL / "checks.yaml"))
    doc["checks"] = [c for c in doc["checks"] if c["id"] == "change-plan.status-values"]
    [out] = run_declared(CheckEnv(f, "", tmp_path, [], {}, {}, frozenset()), doc)
    assert out.status == "fail" and "Workshop, Retired" in out.detail
    f["acceptance_criteria"][0]["text"] += " Given a Workshop or Retired vehicle, then it is not."
    [out] = run_declared(CheckEnv(f, "", tmp_path, [], {}, {}, frozenset()), doc)
    assert out.status == "pass", out.detail
