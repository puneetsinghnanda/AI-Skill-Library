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
from tsl.harness.verify import _sast_in_change, _with_log, changed_files, changed_lines

ORDERS = "api/src/routes/orders.js"


def _res(
    path: str,
    line: int | None,
    rule: str,
    level: str = "error",
    end: int | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """A result as Semgrep writes it: no level of its own, the level is on its rule (_sarif)."""
    region: dict[str, Any] = {"startColumn": 1}
    if line is not None:
        region["startLine"] = line
    if end is not None:
        region["endLine"] = end
    loc = {"physicalLocation": {"artifactLocation": {"uri": path}, "region": region}}
    return {
        "ruleId": rule,
        "_level": level,
        "message": {"text": f"{rule} found"},
        "locations": [loc],
        **extra,
    }


def _run(results: list[Any]) -> dict[str, Any]:
    """A Semgrep run: each rule once in tool.driver.rules with its defaultConfiguration.level,
    results pointing at it by ruleIndex."""
    rules: list[dict[str, Any]] = []
    out: list[Any] = []
    for r in results:
        if not isinstance(r, dict):
            out.append(r)
            continue
        r = dict(r)
        level = r.pop("_level", "error")
        ids = [x["id"] for x in rules]
        if r["ruleId"] not in ids:
            rules.append({"id": r["ruleId"], "defaultConfiguration": {"level": level}})
            ids.append(r["ruleId"])
        r["ruleIndex"] = ids.index(r["ruleId"])
        out.append(r)
    return {"tool": {"driver": {"name": "Semgrep OSS", "rules": rules}}, "results": out}


def _sarif(out: Path, results: list[dict[str, Any]]) -> None:
    doc = {"version": "2.1.0", "runs": [_run(results)]}
    out.mkdir(parents=True, exist_ok=True)
    (out / "sast.sarif").write_text(json.dumps(doc), encoding="utf-8")


def _init(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@example.invalid")
    git(repo, "config", "user.name", "t")


# ------------------------------------------------------------------------------ unit
def test_changed_lines_are_the_new_side_of_the_diff(tmp_path: Path) -> None:
    repo = tmp_path / "r"
    _init(repo)
    (repo / "a.js").write_text("one\ntwo\nthree\nfour\n", encoding="utf-8")
    (repo / "gone.js").write_text("x\n", encoding="utf-8")
    (repo / "old.js").write_text("".join(f"line {i}\n" for i in range(1, 21)), encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "a.js").write_text("one\nTWO\nthree\nfour\n++ b/notes\nsix\n", encoding="utf-8")
    (repo / "gone.js").unlink()
    (repo / "new dir").mkdir()
    (repo / "new dir" / "b é.js").write_text("b1\nb2 Á \U0001f601\n", encoding="utf-8")
    moved = (repo / "old.js").read_text(encoding="utf-8").replace("line 7\n", "LINE 7\n")
    (repo / "lib").mkdir()
    (repo / "lib" / "moved.js").write_text(moved, encoding="utf-8")
    (repo / "old.js").unlink()
    git(repo, "add", "-A")
    tree = git(repo, "write-tree")
    files = changed_files(repo, base, tree)
    assert files == {"a.js": "a.js", "new dir/b é.js": "", "lib/moved.js": "old.js"}
    # an added line that reads like a diff header ("+++ b/notes" in -U0) is just a line
    assert changed_lines(repo, base, tree, "a.js") == {2, 5, 6}
    assert changed_lines(repo, base, tree, "new dir/b é.js") == {1, 2}
    # a renamed file: only the line changed on the way, not every moved line
    assert changed_lines(repo, base, tree, "lib/moved.js", "old.js") == {7}
    assert changed_files(repo, base, "0" * 40) is None
    assert changed_lines(repo, base, "0" * 40, "a.js") is None


def test_the_level_comes_from_the_result_else_its_rule() -> None:
    # Semgrep sets no level on a result: an ERROR rule says so in defaultConfiguration.level.
    run = _run(
        [
            _res("api/x.js", 3, "high"),
            _res("api/x.js", 4, "medium", level="warning"),
            _res("api/x.js", 5, "info", level="note"),
            _res("api/x.js", 6, "silenced", suppressions=[{"kind": "inSource"}]),
            _res("api/x.js", 7, "passed", kind="pass"),
            "not a result",
        ]
    )
    # ESLint and ruff put the level on the result, which wins over the rule's
    run["results"].append(
        {"ruleId": "no-eval", "level": "error", "message": {"text": "eval"}, "locations": []}
    )
    run["results"].append({**run["results"][1], "level": "error"})  # a medium rule raised
    text = json.dumps({"runs": [run]})
    found = sarif_error_results(text, default_rule="sast")
    assert [(r.path, r.line) for r in found] == [("api/x.js", 3), ("", None), ("api/x.js", 4)]
    assert found[0].text == "api/x.js:3:1 high: high found"
    kept = sarif_error_results(text, keep_suppressed=True)
    assert ("api/x.js", 6) in [(r.path, r.line) for r in kept]
    # a rule found by id when the result gives no index
    by_id = {"runs": [{**run, "results": [{"ruleId": "high", "locations": []}]}]}
    assert len(sarif_error_results(json.dumps(by_id))) == 1


def test_a_report_of_the_wrong_shape_never_raises() -> None:
    for doc in (
        "not json",
        "[]",
        {"runs": "x"},
        {"runs": [1, {"results": "x"}]},
        {"runs": [{"originalUriBaseIds": {"SRC": "x"}, "results": [{"level": "error"}]}]},
        {"runs": [{"tool": {"driver": {"rules": ["x"]}}, "results": [{"ruleIndex": 0}]}]},
        {"runs": [{"results": [{"level": "error", "locations": ["x"], "message": "m"}]}]},
        {"runs": [{"results": [{"level": "error", "locations": [{"physicalLocation": 1}]}]}]},
    ):
        text = doc if isinstance(doc, str) else json.dumps(doc)
        for r in sarif_error_results(text):
            assert r.line is None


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
    _init(repo)
    (repo / "api/src/routes").mkdir(parents=True)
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


def _gate(tmp_path: Path, repo: Path, change: dict[str, Any], results: list[Any]) -> StepResult:
    out = tmp_path / "out"
    _sarif(out, results)
    steps = _steps()
    _sast_in_change(PROF, steps, out, "runs/r/verifier/impl/a1", repo, change)
    return steps[0]


def test_a_finding_that_spans_a_changed_line_fails(tmp_path: Path) -> None:
    repo, change = _repo_with_change(tmp_path)  # line 3 is new
    assert _gate(tmp_path, repo, change, [_res(ORDERS, 2, "exec", end=3)]).code == "E-H3-04"
    assert _gate(tmp_path, repo, change, [_res(ORDERS, 1, "exec", end=2)]).status == "pass"


def test_a_finding_without_a_line_in_a_changed_file_fails(tmp_path: Path) -> None:
    repo, change = _repo_with_change(tmp_path)
    assert _gate(tmp_path, repo, change, [_res(ORDERS, None, "whole-file")]).code == "E-H3-04"


def test_a_step_cannot_waive_its_own_finding_in_the_source(tmp_path: Path) -> None:
    # eval(req.body) // nosemgrep: Semgrep marks the result suppressed in the source
    repo, change = _repo_with_change(tmp_path)
    silenced = _res(ORDERS, 3, "eval", suppressions=[{"kind": "inSource"}])
    assert _gate(tmp_path, repo, change, [silenced]).code == "E-H3-04"
    # one on a line the step did not touch stays with the base
    old = _res(ORDERS, 1, "eval", suppressions=[{"kind": "inSource"}])
    assert _gate(tmp_path, repo, change, [old]).status == "pass"


def test_a_relative_path_never_matches_another_file_with_the_same_ending(tmp_path: Path) -> None:
    repo = tmp_path / "product"
    _init(repo)
    (repo / "api").mkdir()
    (repo / "index.js").write_text("a\n", encoding="utf-8")
    (repo / "api/index.js").write_text("old\nold\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "index.js").write_text("a\nb\n", encoding="utf-8")
    git(repo, "add", "-A")
    change = {"base_sha": base, "tree_sha": git(repo, "write-tree"), "files": ["index.js"]}
    step = _gate(tmp_path, repo, change, [_res("api/index.js", 2, "old-high")])
    assert step.status == "pass", step


def test_a_moved_file_only_answers_for_the_lines_changed_on_the_way(tmp_path: Path) -> None:
    repo = tmp_path / "product"
    _init(repo)
    body = "".join(f"x{i} = 1\n" for i in range(1, 21))
    (repo / "utils.js").write_text(body, encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "mv", "utils.js", "lib.js")
    tree = git(repo, "write-tree")
    change = {"base_sha": base, "tree_sha": tree, "files": ["lib.js", "utils.js"]}
    assert _gate(tmp_path, repo, change, [_res("lib.js", 3, "old-high")]).status == "pass"


def test_without_the_diff_every_finding_in_a_changed_file_counts(tmp_path: Path) -> None:
    repo, change = _repo_with_change(tmp_path)
    change = {**change, "tree_sha": "0" * 40}  # git can't read it
    assert _gate(tmp_path, repo, change, [_res(ORDERS, 1, "high")]).code == "E-H3-04"
    assert _gate(tmp_path, repo, change, [_res("api/other.js", 1, "high")]).status == "pass"
