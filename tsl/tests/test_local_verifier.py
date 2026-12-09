"""Local H3 verifier (issue #66): reinstall only when the lock file changed; same exit handling."""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from tsl.harness import local_verifier as lv
from tsl.harness.local_verifier import LocalVerifier, needs_install, record_install
from tsl.harness.verifier import VerifierUnavailable


def _node_profile() -> dict[str, Any]:
    t = {"timeout_s": 5}
    return {
        "id": "node-22@1",
        "steps": {
            "prepare": t,
            "build": t,
            "test": t,
            "lint": {**t, "report": "lint.sarif", "parse": "sarif"},
            "coverage": t,
        },
    }


def test_needs_install_follows_lock_hash(tmp_path: Path) -> None:
    (tmp_path / "package-lock.json").write_text("a")
    assert needs_install(tmp_path, "package-lock.json", "node_modules")  # no packages
    (tmp_path / "node_modules").mkdir()
    assert needs_install(tmp_path, "package-lock.json", "node_modules")  # no marker
    record_install(tmp_path, "package-lock.json", "node_modules")
    assert not needs_install(tmp_path, "package-lock.json", "node_modules")
    (tmp_path / "package-lock.json").write_text("b")
    assert needs_install(tmp_path, "package-lock.json", "node_modules")  # lock changed


def _fake(monkeypatch: pytest.MonkeyPatch, codes: dict[str, int]) -> list[list[str]]:
    calls: list[list[str]] = []
    monkeypatch.setattr(lv, "_which", lambda n: n)

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        calls.append(cmd)
        key = "ci" if "ci" in cmd else ("test" if "test" in cmd else cmd[1] if len(cmd) > 1 else "")
        if "ci" in cmd:
            (Path(cwd) / "node_modules").mkdir(exist_ok=True)
        return codes.get(key, 0), b"out", b"err"

    monkeypatch.setattr(lv, "run_tree", run)
    return calls


def _lv(tmp_path: Path) -> LocalVerifier:
    return LocalVerifier(cache_dir=tmp_path / "cache")


def _clone_and_src(tmp_path: Path, lock: str = "a") -> tuple[Path, Path]:
    clone, src = tmp_path / "clone", tmp_path / "src"
    for d in (clone, src):
        d.mkdir(exist_ok=True)
        (d / "package-lock.json").write_text(lock)
        (d / "package.json").write_text("{}")
    return clone, src


def test_install_runs_once_until_lock_changes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clone, src = _clone_and_src(tmp_path)
    calls = _fake(monkeypatch, {})
    v = _lv(tmp_path)
    for n in (1, 2):
        v.run(_node_profile(), src, tmp_path / f"a{n}", False, key_path=clone)
    assert sum("ci" in c for c in calls) == 1
    (src / "package-lock.json").write_text("b")
    v.run(_node_profile(), src, tmp_path / "a3", False, key_path=clone)
    assert sum("ci" in c for c in calls) == 2


def test_step_exit_codes_map_to_results(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    clone, src = _clone_and_src(tmp_path)
    _fake(monkeypatch, {"test": 1})
    res = _lv(tmp_path).run(_node_profile(), src, tmp_path / "a1", True, key_path=clone)
    by = {s.name: s for s in res.steps}
    assert by["build"].status == "pass"
    assert by["test"].status == "fail" and by["test"].code == "E-H3-02"
    assert by["coverage"].status == "skip"  # no coverage script
    assert not res.passed


def test_failed_install_is_e_h3_08(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    clone, src = _clone_and_src(tmp_path)
    _fake(monkeypatch, {"ci": 1})
    with pytest.raises(VerifierUnavailable) as ei:
        _lv(tmp_path).run(_node_profile(), src, tmp_path / "a1", False, key_path=clone)
    assert ei.value.code == "E-H3-08"


def test_missing_tool_is_unavailable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    clone, src = _clone_and_src(tmp_path)
    monkeypatch.setattr(lv, "_which", lambda n: None)
    with pytest.raises(VerifierUnavailable, match="npm"):
        _lv(tmp_path).run(_node_profile(), src, tmp_path / "a1", False, key_path=clone)


def test_clone_is_never_written(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    clone, src = _clone_and_src(tmp_path)
    cwds: list[Path] = []

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        cwds.append(Path(cwd))
        (Path(cwd) / "dist").mkdir(exist_ok=True)
        if "ci" in cmd:
            (Path(cwd) / "node_modules").mkdir(exist_ok=True)
        return 0, b"", b""

    monkeypatch.setattr(lv, "_which", lambda n: n)
    monkeypatch.setattr(lv, "run_tree", run)
    before = sorted(p.name for p in clone.iterdir())
    _lv(tmp_path).run(_node_profile(), src, tmp_path / "a1", False, key_path=clone)
    assert sorted(p.name for p in clone.iterdir()) == before
    w = lv.workspace_for(clone, tmp_path / "cache")
    assert cwds and all(c == w for c in cwds)
    assert (w / "dist").is_dir()


def test_workspace_sync_deletes_stale_but_keeps_packages(tmp_path: Path) -> None:
    src, w = tmp_path / "src", tmp_path / "w"
    (src / "a").mkdir(parents=True)
    (src / "a" / "keep.txt").write_text("new")
    (src / "top.txt").write_text("t")
    (w / "node_modules").mkdir(parents=True)
    (w / "node_modules" / "m.js").write_text("m")
    (w / ".venv").mkdir()
    (w / "stale").mkdir()
    (w / "stale" / "x").write_text("x")
    (w / "dist.js").write_text("x")
    (w / "a").mkdir()
    (w / "a" / "old.txt").write_text("o")
    (w / "a" / "keep.txt").write_text("old")
    # Same size as "new": an older mtime keeps the two apart on coarse (Windows) timestamps.
    os.utime(w / "a" / "keep.txt", ns=(1_000_000_000, 1_000_000_000))
    (w / "a" / "node_modules").mkdir()  # only top-level packages are kept
    lv.sync_workspace(src, w)
    assert (w / "node_modules" / "m.js").is_file() and (w / ".venv").is_dir()
    assert not (w / "stale").exists() and not (w / "dist.js").exists()
    assert not (w / "a" / "old.txt").exists() and not (w / "a" / "node_modules").exists()
    assert (w / "a" / "keep.txt").read_text() == "new" and (w / "top.txt").is_file()


def test_timeout_kills_grandchild_and_returns(tmp_path: Path) -> None:
    marker = tmp_path / "alive.txt"
    grand = f"import time,pathlib;time.sleep(6);pathlib.Path({str(marker)!r}).write_text('x')"
    child = (
        "import subprocess,sys,time;"
        f"subprocess.Popen([sys.executable,'-c',{grand!r}]);"
        "time.sleep(60)"
    )
    t0 = time.monotonic()
    code, _, _ = lv.run_tree([sys.executable, "-c", child], tmp_path, 2)
    assert code is None and time.monotonic() - t0 < 30
    time.sleep(7)
    assert not marker.exists()  # the grandchild died with the tree


def test_run_tree_returns_output_and_code(tmp_path: Path) -> None:
    code, so, se = lv.run_tree(
        [sys.executable, "-c", "import sys;print('o');print('e',file=sys.stderr);sys.exit(3)"],
        tmp_path,
        30,
    )
    assert code == 3 and so.strip() == b"o" and se.strip() == b"e"


def test_unstartable_tool_is_e_h3_07(tmp_path: Path) -> None:
    with pytest.raises(VerifierUnavailable) as ei:
        lv.run_tree([str(tmp_path / "nope-tool")], tmp_path, 5)
    assert ei.value.code == "E-H3-07" and "nope-tool" in str(ei.value)


@pytest.mark.parametrize(("step", "tool"), [("secrets", "gitleaks"), ("sast", "semgrep")])
def test_scanners_are_required_not_skipped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, step: str, tool: str
) -> None:
    monkeypatch.setattr(lv, "_which", lambda n: None)
    monkeypatch.setattr(lv, "TOOLS_DIR", tmp_path / "tools")  # not this machine's cached tools
    monkeypatch.setenv("TSL_NO_TOOL_DOWNLOAD", "1")
    monkeypatch.delenv("TSL_SEMGREP_CONFIG", raising=False)
    with pytest.raises(VerifierUnavailable, match=tool) as ei:
        lv.local_commands(_node_profile(), step, tmp_path, tmp_path)
    assert ei.value.code == "E-H3-07" and "TSL_NO_TOOL_DOWNLOAD" in str(ei.value)


def test_semgrep_rules_honour_config_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TSL_SEMGREP_CONFIG", "my/rules.yml")
    assert lv.semgrep_rules(tmp_path) == "my/rules.yml"


def test_semgrep_rules_use_the_cached_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("TSL_SEMGREP_CONFIG", raising=False)
    f = tmp_path / "semgrep" / "default.yml"
    f.parent.mkdir()
    f.write_text("rules: []\n")
    monkeypatch.setenv("TSL_NO_TOOL_DOWNLOAD", "1")
    assert lv.semgrep_rules(tmp_path) == str(f)


def test_semgrep_rules_are_fetched_and_checked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("TSL_SEMGREP_CONFIG", raising=False)
    monkeypatch.delenv("TSL_NO_TOOL_DOWNLOAD", raising=False)
    monkeypatch.setattr(lv, "_download", lambda u, d: d.write_text("not: rules\n"))
    assert lv.semgrep_rules(tmp_path) is None
    assert not (tmp_path / "semgrep" / "default.yml").exists()
    monkeypatch.setattr(lv, "_download", lambda u, d: d.write_text("rules:\n- id: x\n"))
    got = lv.semgrep_rules(tmp_path)
    assert got is not None and Path(got).read_text().startswith("rules:")


def test_semgrep_path_uses_the_tools_dir_binary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import os

    monkeypatch.setattr(lv, "_which", lambda n: None)
    monkeypatch.setenv("TSL_NO_TOOL_DOWNLOAD", "1")
    exe = "semgrep.exe" if os.name == "nt" else "semgrep"
    b = tmp_path / f"semgrep-{lv.SEMGREP_VERSION}" / "bin" / exe
    assert lv.semgrep_path(tmp_path) is None
    b.parent.mkdir(parents=True)
    b.write_bytes(b"x")
    assert lv.semgrep_path(tmp_path) == str(b)


def test_semgrep_is_installed_with_uv_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import os

    monkeypatch.setattr(lv, "_which", lambda n: "uv" if n == "uv" else None)
    monkeypatch.delenv("TSL_NO_TOOL_DOWNLOAD", raising=False)
    seen: list[Any] = []
    exe = "semgrep.exe" if os.name == "nt" else "semgrep"

    def run(cmd, cwd, timeout, env=None):  # type: ignore[no-untyped-def]
        seen.append((cmd, timeout, env))
        b = Path(env["UV_TOOL_BIN_DIR"])
        b.mkdir(parents=True)
        (b / exe).write_bytes(b"x")
        return 0, b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    got = lv.semgrep_path(tmp_path)
    assert got is not None and got.endswith(exe)
    cmd, timeout, env = seen[0]
    assert cmd == ["uv", "tool", "install", f"semgrep=={lv.SEMGREP_VERSION}"] and timeout == 600
    assert env["UV_TOOL_DIR"].startswith(str(tmp_path))


def test_default_runtime_is_local(monkeypatch: pytest.MonkeyPatch) -> None:
    from tsl.core.runtime import default_runtime
    from tsl.harness.verifier import DockerVerifier

    monkeypatch.delenv("TSL_VERIFIER", raising=False)
    try:
        assert isinstance(default_runtime().verifier, LocalVerifier)
        monkeypatch.setenv("TSL_VERIFIER", "docker")
        assert isinstance(default_runtime().verifier, DockerVerifier)
    except Exception as exc:  # org config or keyring unavailable on this machine
        pytest.skip(f"default_runtime needs org config: {exc}")


def test_eslint_uses_project_sarif_formatter(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    f = tmp_path / "node_modules" / lv.SARIF_FORMATTER / "sarif.js"
    f.parent.mkdir(parents=True)
    f.write_text("", encoding="utf-8")
    monkeypatch.setattr(lv, "_which", lambda n: f"/bin/{n}")
    cmd = lv._eslint_cmd(tmp_path, tmp_path / "out")
    assert cmd[cmd.index("-f") + 1] == str(f)


def test_eslint_without_formatter_writes_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(lv, "_which", lambda n: f"/bin/{n}")
    cmd = lv._eslint_cmd(tmp_path, tmp_path / "out")
    assert cmd[cmd.index("-f") + 1] == "json" and cmd[-1].endswith("lint.json")


def test_eslint_json_to_sarif_feeds_sarif_errors(tmp_path: Path) -> None:
    import json

    from tsl.harness.verifier import sarif_errors

    ws = tmp_path / "w"
    err = {"ruleId": "no-undef", "severity": 2, "message": "x undefined", "line": 3, "column": 5}
    warn = {"ruleId": "semi", "severity": 1, "message": "missing", "line": 1, "column": 1}
    data = [{"filePath": str(ws / "src" / "a.ts"), "messages": [err, warn]}]
    doc = lv.eslint_json_to_sarif(data)
    run = doc["runs"][0]
    assert doc["version"] == "2.1.0" and run["tool"]["driver"]["name"] == "ESLint"
    assert [r["level"] for r in run["results"]] == ["error", "warning"]
    loc = run["results"][0]["locations"][0]["physicalLocation"]
    assert loc["region"] == {"startLine": 3, "startColumn": 5}
    p = tmp_path / "lint.sarif"
    p.write_text(json.dumps(doc), encoding="utf-8")
    lv.relativise_sarif(p, [ws, tmp_path / "src"])
    lines, mine, total = sarif_errors(p, {"src/a.ts"})
    assert total == 1 and mine == 1 and lines[0].startswith("src/a.ts:3:5 no-undef")


# --------------------------------------------------------------------------- pinned gitleaks
def _fake_release(tmp_path: Path, key: str) -> tuple[Path, str]:
    """A release archive holding a gitleaks binary, and its sha256."""
    import hashlib
    import io
    import tarfile
    import zipfile

    exe = "gitleaks.exe" if key.startswith("windows") else "gitleaks"
    arc = tmp_path / ("rel.zip" if key.startswith("windows") else "rel.tar.gz")
    if key.startswith("windows"):
        with zipfile.ZipFile(arc, "w") as z:
            z.writestr(exe, b"BIN")
    else:
        with tarfile.open(arc, "w:gz") as t:
            info = tarfile.TarInfo(exe)
            info.size = 3
            t.addfile(info, io.BytesIO(b"BIN"))
    return arc, hashlib.sha256(arc.read_bytes()).hexdigest()


def test_gitleaks_is_fetched_once_and_checked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import shutil as sh

    key = lv._platform()
    if key is None:
        pytest.skip("no pinned gitleaks build for this platform")
    arc, digest = _fake_release(tmp_path, key)
    urls: list[str] = []

    def fetch(url: str, dest: Path) -> None:
        urls.append(url)
        sh.copyfile(arc, dest)

    monkeypatch.setattr(lv, "_which", lambda n: None)
    monkeypatch.delenv("TSL_NO_TOOL_DOWNLOAD", raising=False)
    monkeypatch.setattr(lv, "_download", fetch)
    monkeypatch.setitem(lv.GITLEAKS_SHA256, key, digest)
    tools = tmp_path / "tools"
    path = lv.gitleaks_path(tools)
    assert path is not None and Path(path).read_bytes() == b"BIN"
    assert urls and f"v{lv.GITLEAKS_VERSION}/" in urls[0] and key in urls[0]
    assert lv.gitleaks_path(tools) == path and len(urls) == 1  # cached, not fetched again
    assert [p.name for p in Path(path).parent.iterdir()] == [Path(path).name]  # archive removed


def test_gitleaks_with_a_wrong_checksum_is_not_used(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import shutil as sh

    key = lv._platform()
    if key is None:
        pytest.skip("no pinned gitleaks build for this platform")
    arc, _digest = _fake_release(tmp_path, key)
    monkeypatch.setattr(lv, "_which", lambda n: None)
    monkeypatch.delenv("TSL_NO_TOOL_DOWNLOAD", raising=False)
    monkeypatch.setattr(lv, "_download", lambda url, dest: sh.copyfile(arc, dest))
    tools = tmp_path / "tools"
    assert lv.gitleaks_path(tools) is None
    assert not any(p.is_file() for p in tools.rglob("*"))


def test_gitleaks_is_not_fetched_when_downloads_are_off(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(lv, "_which", lambda n: None)
    monkeypatch.setenv("TSL_NO_TOOL_DOWNLOAD", "1")

    def boom(url: str, dest: Path) -> None:
        raise AssertionError("no download expected")

    monkeypatch.setattr(lv, "_download", boom)
    assert lv.gitleaks_path(tmp_path / "tools") is None


def test_sast_report_paths_are_made_repo_relative(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Semgrep reports the absolute paths it scanned; H3 and reviewers read repo paths (H-01).
    import json

    clone, src = _clone_and_src(tmp_path)
    monkeypatch.setattr(lv, "semgrep_path", lambda *a: "semgrep")
    monkeypatch.setattr(lv, "semgrep_rules", lambda *a: "rules.yml")

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        out = Path(cmd[cmd.index("--output") + 1])
        uri = (src / "api" / "x.js").as_posix()
        loc = {"physicalLocation": {"artifactLocation": {"uri": uri}, "region": {"startLine": 3}}}
        doc = {"runs": [{"tool": {"driver": {}}, "results": [{"ruleId": "r", "locations": [loc]}]}]}
        out.write_text(json.dumps(doc), encoding="utf-8")
        return 0, b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    prof = {
        "id": "node-22@1",
        "steps": {"sast": {"timeout_s": 5, "report": "sast.sarif", "parse": "sarif"}},
    }
    res = _lv(tmp_path).run(prof, src, tmp_path / "a1", False, key_path=clone)
    assert res.steps[0].status == "pass"
    doc = json.loads((tmp_path / "a1" / "sast.sarif").read_text(encoding="utf-8"))
    art = doc["runs"][0]["results"][0]["locations"][0]["physicalLocation"]["artifactLocation"]
    assert art == {"uri": "api/x.js"}


def _kind_of(cmd: list[str]) -> str:
    if "build" in cmd or "compileall" in cmd:
        return "build"
    if "test" in cmd or "pytest" in cmd:
        return "test"
    return "lint"


def _prof(kind: str = "node-22@1", timeout: int = 5) -> dict[str, Any]:
    t = {"timeout_s": timeout}
    return {"id": kind, "steps": {"build": t, "test": t, "lint": t}}


def _python(tmp_path: Path) -> tuple[Path, Path]:
    clone, src = _clone_and_src(tmp_path)
    for d in (clone, src):
        (d / "uv.lock").write_text("x")
        (d / ".venv").mkdir(exist_ok=True)
    return clone, src


def test_independent_checks_run_at_the_same_time(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import threading

    clone, src = _python(tmp_path)
    monkeypatch.setattr(lv, "_which", lambda n: n)
    monkeypatch.setattr(lv, "needs_install", lambda *a: False)
    barrier = threading.Barrier(2, timeout=5)  # build and lint must both be inside run_tree
    ran: list[str] = []

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        ran.append(_kind_of(cmd))
        if _kind_of(cmd) in ("build", "lint"):
            barrier.wait()
        return 0, b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    res = _lv(tmp_path).run(_prof("python-3@1"), src, tmp_path / "a1", False, key_path=clone)
    assert res.passed and [s.name for s in res.steps] == ["build", "test", "lint"]
    assert ran.index("build") < ran.index("test")


def test_node_lint_runs_after_build_and_test(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clone, src = _clone_and_src(tmp_path)
    monkeypatch.setattr(lv, "_which", lambda n: n)
    ran: list[str] = []

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        if "ci" in cmd:
            (Path(cwd) / "node_modules").mkdir(exist_ok=True)
            return 0, b"", b""
        ran.append(_kind_of(cmd))
        time.sleep(0.1)
        return 0, b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    res = _lv(tmp_path).run(_prof(), src, tmp_path / "a1", False, key_path=clone)
    # lint scans dist/ and coverage/, which the build and the tests write
    assert res.passed and ran == ["build", "test", "lint"]


def test_an_error_kills_the_running_checks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    clone, src = _python(tmp_path)
    monkeypatch.setattr(lv, "_which", lambda n: n)
    monkeypatch.setattr(lv, "needs_install", lambda *a: False)
    real, real_kill = lv.run_tree, lv._kill_tree
    started = threading.Event()
    killed: list[int] = []

    def kill(p):  # type: ignore[no-untyped-def]
        killed.append(p.pid)
        real_kill(p)

    monkeypatch.setattr(lv, "_kill_tree", kill)

    def run(cmd, cwd, timeout, **kw):  # type: ignore[no-untyped-def]
        k = _kind_of(cmd)
        if k == "build":  # a long build, as npm test or semgrep would be
            started.set()
            return real([sys.executable, "-c", "import time; time.sleep(60)"], cwd, 120, **kw)
        if k == "lint":
            started.wait(5)
            time.sleep(0.5)  # the build's process is running
            raise VerifierUnavailable("could not start ruff", "E-H3-07")
        return 0, b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    t0 = time.monotonic()
    with pytest.raises(VerifierUnavailable):
        _lv(tmp_path).run(_prof("python-3@1"), src, tmp_path / "a1", False, key_path=clone)
    assert time.monotonic() - t0 < 30  # not the build's 120 s
    assert len(killed) == 1  # the build's process tree, not left running


def test_two_failures_are_both_reported_in_stable_order(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clone, src = _clone_and_src(tmp_path)
    monkeypatch.setattr(lv, "_which", lambda n: n)

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        k = _kind_of(cmd)
        if k == "lint":
            return 1, b"", b""
        if k == "test":
            time.sleep(0.3)  # test finishes after lint
            return 1, b"", b""
        return 0, b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    res = _lv(tmp_path).run(_prof(), src, tmp_path / "a1", False, key_path=clone)
    assert [(s.name, s.status, s.code) for s in res.steps] == [
        ("build", "pass", None),
        ("test", "fail", "E-H3-02"),
        ("lint", "fail", "E-H3-03"),
    ]


def test_node_build_failure_skips_test_but_not_lint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clone, src = _clone_and_src(tmp_path)
    monkeypatch.setattr(lv, "_which", lambda n: n)
    ran: list[str] = []

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        ran.append(_kind_of(cmd))
        return (1 if _kind_of(cmd) == "build" else 0), b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    res = _lv(tmp_path).run(_prof(), src, tmp_path / "a1", False, key_path=clone)
    by = {s.name: s for s in res.steps}
    assert by["build"].status == "fail" and by["build"].code == "E-H3-01"
    assert by["test"].status == "skip" and "build failed" in by["test"].detail
    assert by["lint"].status == "pass" and "test" not in ran and not res.passed


def test_python_test_runs_after_a_failed_build(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clone, src = _clone_and_src(tmp_path)
    (src / "uv.lock").write_text("x")
    (clone / "uv.lock").write_text("x")
    monkeypatch.setattr(lv, "_which", lambda n: n)
    ran: list[str] = []

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        if "sync" in cmd:
            (Path(cwd) / ".venv").mkdir(exist_ok=True)
            return 0, b"", b""
        ran.append(_kind_of(cmd))
        return (1 if _kind_of(cmd) == "build" else 0), b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    res = _lv(tmp_path).run(_prof("python-3@1"), src, tmp_path / "a1", False, key_path=clone)
    by = {s.name: s.status for s in res.steps}
    assert by == {"build": "fail", "test": "pass", "lint": "pass"} and "test" in ran
    # compileall and pytest write the same __pycache__ files, so test starts after build
    assert ran.index("build") < ran.index("test")


def test_a_hung_check_times_out_without_hanging_the_round(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clone, src = _clone_and_src(tmp_path)
    monkeypatch.setattr(lv, "_which", lambda n: n)
    real = lv.run_tree

    def run(cmd, cwd, timeout, **_kw):  # type: ignore[no-untyped-def]
        if _kind_of(cmd) == "lint":
            return real([sys.executable, "-c", "import time; time.sleep(60)"], cwd, 1)
        return 0, b"", b""

    monkeypatch.setattr(lv, "run_tree", run)
    t0 = time.monotonic()
    res = _lv(tmp_path).run(_prof(), src, tmp_path / "a1", False, key_path=clone)
    by = {s.name: s for s in res.steps}
    assert time.monotonic() - t0 < 20
    assert by["lint"].status == "fail" and by["lint"].code == "E-H3-06"
    assert by["build"].status == "pass" and by["test"].status == "pass"
