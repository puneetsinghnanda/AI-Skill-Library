"""Local H3 verifier (issue #66): reinstall only when the lock file changed; same exit handling."""

from __future__ import annotations

import subprocess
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

    def run(cmd, **kw):  # type: ignore[no-untyped-def]
        calls.append(cmd)
        key = "ci" if "ci" in cmd else ("test" if "test" in cmd else cmd[1] if len(cmd) > 1 else "")
        if "ci" in cmd:
            (Path(kw["cwd"]) / "node_modules").mkdir(exist_ok=True)
        return subprocess.CompletedProcess(cmd, codes.get(key, 0), b"out", b"err")

    monkeypatch.setattr("tsl.harness.local_verifier.subprocess.run", run)
    return calls


def test_install_runs_once_until_lock_changes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "package-lock.json").write_text("a")
    (tmp_path / "package.json").write_text("{}")
    calls = _fake(monkeypatch, {})
    for n in (1, 2):
        LocalVerifier().run(_node_profile(), tmp_path, tmp_path / f"a{n}", False, project=tmp_path)
    assert sum("ci" in c for c in calls) == 1
    (tmp_path / "package-lock.json").write_text("b")
    LocalVerifier().run(_node_profile(), tmp_path, tmp_path / "a3", False, project=tmp_path)
    assert sum("ci" in c for c in calls) == 2


def test_step_exit_codes_map_to_results(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{}")
    _fake(monkeypatch, {"test": 1})
    res = LocalVerifier().run(_node_profile(), tmp_path, tmp_path / "a1", True, project=tmp_path)
    by = {s.name: s for s in res.steps}
    assert by["build"].status == "pass"
    assert by["test"].status == "fail" and by["test"].code == "E-H3-02"
    assert by["coverage"].status == "skip"  # no coverage script
    assert not res.passed


def test_failed_install_is_e_h3_08(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _fake(monkeypatch, {"ci": 1})
    with pytest.raises(VerifierUnavailable) as ei:
        LocalVerifier().run(_node_profile(), tmp_path, tmp_path / "a1", False, project=tmp_path)
    assert ei.value.code == "E-H3-08"


def test_missing_tool_is_unavailable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(lv, "_which", lambda n: None)
    with pytest.raises(VerifierUnavailable, match="npm"):
        LocalVerifier().run(_node_profile(), tmp_path, tmp_path / "a1", False, project=tmp_path)


def test_scanners_skip_when_not_installed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(lv, "_which", lambda n: None)
    assert lv.local_commands(_node_profile(), "secrets", tmp_path, tmp_path) is None
    assert lv.local_commands(_node_profile(), "sast", tmp_path, tmp_path) is None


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


def test_eslint_without_formatter_is_plain(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(lv, "_which", lambda n: None if n == "npm" else f"/bin/{n}")
    monkeypatch.setattr(lv, "TOOLS_DIR", tmp_path / "tools")
    assert lv.sarif_formatter(tmp_path, tmp_path / "tools") is None
    assert "-f" not in lv._eslint_cmd(tmp_path, tmp_path / "out")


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
