"""H3 SAST fails on a high-severity finding in the lines the step changed (SDD-03 §4.5, E-H3-04).

Semgrep runs without --error, so it exits 0 whatever it finds; the step used to pass on its exit
code alone and could never block a change (harness validation H-01, October draft 15).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from e2e_steps import SESSION
from helpers import World, git
from test_e2e_code import _code_run
from tsl.harness.verifier import StepResult, sarif_error_results
from tsl.harness.verify import _sast_in_change, _with_log, changed_lines

ORDERS = "api/src/routes/orders.js"


def _res(path: str, line: int, rule: str, level: str = "error", **extra: Any) -> dict[str, Any]:
    loc = {
        "physicalLocation": {
            "artifactLocation": {"uri": path},
            "region": {"startLine": line, "startColumn": 1},
        }
    }
    return {
        "ruleId": rule,
        "level": level,
        "message": {"text": f"{rule} found"},
        "locations": [loc],
        **extra,
    }


def _sarif(out: Path, results: list[dict[str, Any]]) -> None:
    doc = {
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "Semgrep"}}, "results": results}],
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "sast.sarif").write_text(json.dumps(doc), encoding="utf-8")


# ------------------------------------------------------------------------------ unit
def test_changed_lines_are_the_new_side_of_the_diff(tmp_path: Path) -> None:
    repo = tmp_path / "r"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@example.invalid")
    git(repo, "config", "user.name", "t")
    (repo / "a.js").write_text("one\ntwo\nthree\nfour\n", encoding="utf-8")
    (repo / "gone.js").write_text("x\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "a.js").write_text("one\nTWO\nthree\nfour\nfive\nsix\n", encoding="utf-8")
    (repo / "gone.js").unlink()
    (repo / "new dir").mkdir()
    (repo / "new dir" / "b.js").write_text("b1\nb2\n", encoding="utf-8")
    git(repo, "add", "-A")
    tree = git(repo, "write-tree")
    lines = changed_lines(repo, base, tree)
    assert lines == {"a.js": {2, 5, 6}, "new dir/b.js": {1, 2}}


def test_only_unsuppressed_error_results_count() -> None:
    doc = {
        "runs": [
            {
                "results": [
                    _res("api/x.js", 3, "high"),
                    _res("api/x.js", 4, "medium", level="warning"),
                    _res("api/x.js", 5, "note", level="note"),
                    _res("api/x.js", 6, "silenced", suppressions=[{"kind": "inSource"}]),
                    "not a result",
                ]
            }
        ]
    }
    found = sarif_error_results(json.dumps(doc), default_rule="sast")
    assert [(r.path, r.line) for r in found] == [("api/x.js", 3)]
    assert found[0].text == "api/x.js:3:1 high: high found"
    assert sarif_error_results("not json") == [] and sarif_error_results("[]") == []


def _steps() -> list[StepResult]:
    return [StepResult("sast", "pass", 0, 10, None, log="sast.log")]


PROF = {"steps": {"sast": {"cmd": "semgrep", "parse": "sarif", "report": "sast.sarif"}}}


def test_without_a_known_change_nothing_is_failed(tmp_path: Path) -> None:
    _sarif(tmp_path, [_res(ORDERS, 1, "high")])
    steps = _steps()
    _sast_in_change(PROF, steps, tmp_path, "runs/r/verifier/impl/a1", tmp_path, None)
    assert steps[0].status == "pass"


def test_a_profile_without_a_sast_report_is_left_alone(tmp_path: Path) -> None:
    _sarif(tmp_path, [_res(ORDERS, 1, "high")])
    steps = _steps()
    prof = {"steps": {"sast": {"cmd": "semgrep", "parse": "sarif"}}}
    change = {"base_sha": "a", "tree_sha": "b", "files": [ORDERS]}
    _sast_in_change(prof, steps, tmp_path, "runs/r/verifier/impl/a1", tmp_path, change)
    assert steps[0].status == "pass"


def test_the_failure_detail_names_the_findings_not_the_log(tmp_path: Path) -> None:
    s = StepResult(
        "sast", "fail", 0, 10, None, "E-H3-04", "sast: 1 high-severity finding", "sast.log"
    )
    (tmp_path / "sast.log").write_text("semgrep noise\n", encoding="utf-8")
    assert _with_log(s, tmp_path, "runs/r/verifier/impl/a1", "sast.sarif") == s.detail


# ------------------------------------------------------------------------------ end to end
def _with_sast_report(world: World, results_for: Any) -> None:
    prof = world.plugin / "verifiers/node-20@1/profile.yaml"
    text = prof.read_text(encoding="utf-8")
    old = 'sast: {cmd: "semgrep --sarif -o /out/sast.sarif", timeout_s: 300, parse: sarif}'
    assert old in text
    prof.write_text(text.replace(old, old[:-1] + ", report: sast.sarif}", 1), encoding="utf-8")
    run = world.verifier.run

    def run_with_report(
        profile: dict[str, Any], worktree: Path, out_dir: Path, with_coverage: bool
    ) -> Any:
        _sarif(out_dir, results_for(worktree))
        return run(profile, worktree, out_dir, with_coverage)

    world.verifier.run = run_with_report  # type: ignore[method-assign]


def _h3(world: World, art: str) -> tuple[int, dict[str, Any]]:
    code, env, _, err = world.cli(["verify", art, "--gates", "H3", "--json"], session=SESSION)
    assert env is not None, err
    return code, next(g for g in env["data"]["gates"] if g["id"] == "H3")


def _last_line(worktree: Path) -> int:
    return len((worktree / ORDERS).read_text(encoding="utf-8").splitlines())


def test_h3_fails_on_a_high_finding_in_a_changed_line(world: World) -> None:
    _run_id, info = _code_run(world)  # appends one line to orders.js
    _with_sast_report(
        world,
        lambda wt: [
            _res(ORDERS, _last_line(wt), "javascript.eval-injection"),
            _res(ORDERS, 1, "pre-existing-high"),  # a line the step did not touch
        ],
    )
    code, h3 = _h3(world, info["artifact"])
    assert code == 2 and h3["status"] == "fail", h3
    assert h3["codes"] == ["E-H3-04"]
    assert "1 high-severity finding(s) in lines this step changed" in h3["detail"]
    assert "javascript.eval-injection" in h3["detail"]
    assert "pre-existing-high" not in h3["detail"]


def test_h3_passes_when_findings_are_only_outside_the_change_or_below_high(world: World) -> None:
    _run_id, info = _code_run(world)
    _with_sast_report(
        world,
        lambda wt: [
            _res(ORDERS, 1, "pre-existing-high"),
            _res(ORDERS, _last_line(wt), "medium-on-new-line", level="warning"),
            _res("api/src/other.js", 1, "high-in-another-file"),
        ],
    )
    code, h3 = _h3(world, info["artifact"])
    assert h3["status"] == "pass", h3
    assert code == 0


# ------------------------------------------------------------------------------ without Docker
def _repo_with_change(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    repo = tmp_path / "product"
    (repo / "api/src/routes").mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@example.invalid")
    git(repo, "config", "user.name", "t")
    (repo / ORDERS).write_text("a\nb\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / ORDERS).write_text("a\nb\neval(req.body)\n", encoding="utf-8")
    git(repo, "add", "-A")
    change = {"base_sha": base, "tree_sha": git(repo, "write-tree"), "files": [ORDERS]}
    return repo, change


def test_a_local_scan_with_absolute_paths_still_fails_the_changed_line(tmp_path: Path) -> None:
    # #66 runs H3 on the engineer's machine: Semgrep then reports absolute paths of the
    # scanned copy instead of the container's /src/.
    repo, change = _repo_with_change(tmp_path)
    scanned = tmp_path / "scan copy"
    out = tmp_path / "out"
    _sarif(out, [_res((scanned / ORDERS).as_uri(), 3, "eval-injection")])
    steps = _steps()
    _sast_in_change(PROF, steps, out, "runs/r/verifier/impl/a1", repo, change, scanned=str(scanned))
    assert steps[0].status == "fail" and steps[0].code == "E-H3-04", steps[0]


def test_an_absolute_path_under_another_name_of_the_folder_still_matches(tmp_path: Path) -> None:
    # Windows can name one temp folder two ways (JAPMAN~1.SIN and the long name).
    repo, change = _repo_with_change(tmp_path)
    out = tmp_path / "out"
    _sarif(out, [_res("file:///C:/Users/SOMEON~1/AppData/Local/Temp/x/" + ORDERS, 3, "eval")])
    steps = _steps()
    _sast_in_change(PROF, steps, out, "runs/r/verifier/impl/a1", repo, change, scanned="D:/other")
    assert steps[0].code == "E-H3-04"
    # and an unchanged line in the same file still passes
    _sarif(out, [_res("file:///C:/Users/SOMEON~1/AppData/Local/Temp/x/" + ORDERS, 1, "eval")])
    steps = _steps()
    _sast_in_change(PROF, steps, out, "runs/r/verifier/impl/a1", repo, change, scanned="D:/other")
    assert steps[0].status == "pass"
