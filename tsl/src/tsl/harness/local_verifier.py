"""H3 verifier on the engineer's own machine (issue #66). The default; Docker is an opt-in fallback.

Same steps, exit-code handling and report files as DockerVerifier. Build, lint and tests run in
the engineer's clone (not a copy), so installed packages stay between runs: `prepare` reinstalls
only when the lock file changed since the last install, tracked by a hash stored next to the
packages (node_modules/.tsl-lock-hash or .venv/.tsl-lock-hash). The secrets and SAST scanners run
on the clean source export. gitleaks is fetched once (pinned, sha256-checked) into ~/.truminds/tools
when it is not on PATH; semgrep is optional. A scanner that can't be had is skipped (not failed).
This runs the model's code with the engineer's own access; the PR review is the control.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from tsl.core.hashing import sha256_file
from tsl.harness.verifier import (
    SKIP_EXIT,
    STEP_CODE,
    STEP_ORDER,
    StepResult,
    VerifierResult,
    VerifierUnavailable,
    _attempt_of,
    _write_log,
    compact_sarif,
)

HASH_FILE = ".tsl-lock-hash"


def _which(name: str) -> str | None:
    return shutil.which(name)


def lock_hash(lock: Path) -> str:
    return hashlib.sha256(lock.read_bytes()).hexdigest()


def needs_install(project: Path, lock_name: str, pkg_dir: str) -> bool:
    """True when packages are missing or were installed from a different lock file."""
    lock = project / lock_name
    marker = project / pkg_dir / HASH_FILE
    if not (project / pkg_dir).is_dir() or not lock.is_file() or not marker.is_file():
        return True
    try:
        return marker.read_text(encoding="utf-8").strip() != lock_hash(lock)
    except OSError:
        return True


def record_install(project: Path, lock_name: str, pkg_dir: str) -> None:
    lock = project / lock_name
    if lock.is_file() and (project / pkg_dir).is_dir():
        with contextlib.suppress(OSError):
            (project / pkg_dir / HASH_FILE).write_text(lock_hash(lock), encoding="utf-8")


def _kind(profile: dict[str, Any]) -> str:
    pid = str(profile.get("id", ""))
    if pid.startswith("node"):
        return "node"
    if pid.startswith("python"):
        return "python"
    raise VerifierUnavailable(f"no local runner for profile {pid}")


def _tool(name: str) -> str:
    path = _which(name)
    if not path:
        raise VerifierUnavailable(f"{name} not found on PATH")
    return path


SARIF_FORMATTER = "@microsoft/eslint-formatter-sarif"
TOOLS_DIR = Path.home() / ".truminds" / "tools"


def sarif_formatter(project: Path, tools_dir: Path | None = None) -> str | None:
    """Path to the eslint SARIF formatter: the project's own, else a one-time install in
    ~/.truminds/tools (the Docker image had it globally). None when it can't be had."""
    tools_dir = tools_dir or TOOLS_DIR
    for base in (project, tools_dir):
        f = base / "node_modules" / SARIF_FORMATTER / "sarif.js"
        if f.is_file():
            return str(f)
    npm = _which("npm")
    if not npm:
        return None
    tools_dir.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(
            [
                npm,
                "install",
                "--prefix",
                str(tools_dir),
                "--no-audit",
                "--no-fund",
                SARIF_FORMATTER,
            ],
            capture_output=True,
            timeout=300,
            check=False,
        )
    f = tools_dir / "node_modules" / SARIF_FORMATTER / "sarif.js"
    return str(f) if f.is_file() else None


# gitleaks pinned as in ci-security.yml; sha256 from the release's checksums file. Windows on Arm
# runs the x64 build (there is no arm64 Windows build of this release).
GITLEAKS_VERSION = "8.21.2"
GITLEAKS_SHA256 = {
    "linux_x64": "5bc41815076e6ed6ef8fbecc9d9b75bcae31f39029ceb55da08086315316e3ba",
    "linux_arm64": "654c935542c89f565aabe7bf7c6c500830f116c114f0aeb509d2460c1ac2e6da",
    "darwin_x64": "5b42c6e4b1fd693eaeb2b5b7faa5f17a1434299d4deb2de63d4b2efd7c753128",
    "darwin_arm64": "cad3de5dc9a4d5447d967a70a4d49499c557f04db028274cc324f9ff983f6502",
    "windows_x64": "f238c85e5f47e18fac779ce71ee11091cf70a0a8fb4415f165efba2800eef133",
}


def _platform() -> str | None:
    import platform
    import sys

    osname = {"win32": "windows", "darwin": "darwin"}.get(sys.platform, "linux")
    mach = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(mach)
    if osname == "windows" and arch == "arm64":
        arch = "x64"
    key = f"{osname}_{arch}"
    return key if arch and key in GITLEAKS_SHA256 else None


def _download(url: str, dest: Path) -> None:
    import urllib.request

    with urllib.request.urlopen(url, timeout=120) as r, dest.open("wb") as f:  # noqa: S310
        shutil.copyfileobj(r, f)


def gitleaks_path(tools_dir: Path | None = None) -> str | None:
    """gitleaks on PATH, else the pinned release in ~/.truminds/tools, fetched once and checked
    against its sha256 (the Docker image had it). None when it can't be had: the secrets step is
    then skipped, and secure-code-review reports that no secrets scan ran."""
    found = _which("gitleaks")
    if found:
        return found
    tools_dir = tools_dir or TOOLS_DIR
    key = _platform()
    if key is None:
        return None
    exe = "gitleaks.exe" if key.startswith("windows") else "gitleaks"
    target = tools_dir / f"gitleaks-{GITLEAKS_VERSION}" / exe
    if target.is_file():
        return str(target)
    if os.environ.get("TSL_NO_TOOL_DOWNLOAD"):
        return None
    ext = "zip" if key.startswith("windows") else "tar.gz"
    name = f"gitleaks_{GITLEAKS_VERSION}_{key}.{ext}"
    url = f"https://github.com/gitleaks/gitleaks/releases/download/v{GITLEAKS_VERSION}/{name}"
    target.parent.mkdir(parents=True, exist_ok=True)
    archive = target.parent / name
    part = target.with_name(exe + ".part")
    try:
        _download(url, archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != GITLEAKS_SHA256[key]:
            return None
        if ext == "zip":
            import zipfile

            with zipfile.ZipFile(archive) as z, z.open(exe) as src, part.open("wb") as dst:
                shutil.copyfileobj(src, dst)
        else:
            import tarfile

            with tarfile.open(archive) as t:
                member = t.extractfile(exe)
                if member is None:
                    return None
                with member, part.open("wb") as dst:
                    shutil.copyfileobj(member, dst)
        part.chmod(0o755)
        os.replace(part, target)
    except (OSError, KeyError, ValueError):  # network, bad archive, missing member
        return None
    finally:
        for f in (archive, part):
            with contextlib.suppress(OSError):
                f.unlink()
    return str(target)


def _eslint_cmd(src: Path, out: Path) -> list[str]:
    """eslint with a SARIF report when the formatter is available; plain eslint otherwise, so a
    missing formatter never shows up as a lint failure (the exit code still decides)."""
    base = [_tool("npx"), "--no-install", "eslint", "."]
    fmt = sarif_formatter(src)
    return [*base, "-f", fmt, "-o", str(out / "lint.sarif")] if fmt else base


def local_commands(profile: dict[str, Any], step: str, src: Path, out: Path) -> list[str] | None:
    """argv for one step, or None when the step is not runnable here (the caller skips it).

    Raises VerifierUnavailable when a required tool is missing. Mirrors the profile commands."""
    kind = _kind(profile)
    if step == "secrets":
        g = gitleaks_path()
        if not g:
            return None
        return [
            g,
            "detect",
            "--no-git",
            "--no-banner",
            "--redact",
            "--source",
            str(src),
            "--report-format",
            "sarif",
            "--report-path",
            str(out / "secrets.sarif"),
            "--exit-code",
            "1",
        ]
    if step == "sast":
        s, cfg = _which("semgrep"), os.environ.get("TSL_SEMGREP_CONFIG")
        if not (s and cfg):
            return None
        return [
            s,
            "scan",
            "--config",
            cfg,
            "--metrics",
            "off",
            "--disable-version-check",
            "--sarif",
            "--output",
            str(out / "sast.sarif"),
            str(src),
        ]
    if kind == "node":
        npm = _tool("npm")
        node_cmds: dict[str, list[str]] = {
            "build": [npm, "run", "build", "--if-present"],
            "test": [npm, "test"],
            "lint": _eslint_cmd(src, out),
            "coverage": [npm, "run", "coverage"],
        }
        return node_cmds.get(step)
    uv = [_tool("uv"), "run", "--frozen", "--no-sync"]
    ruff = _which("ruff")
    py_cmds: dict[str, list[str]] = {
        "build": [*uv, "python", "-m", "compileall", "-q", "-x", r"\.venv", "."],
        "test": [*uv, "pytest", f"--junitxml={out / 'junit.xml'}"],
        "lint": [
            *([ruff] if ruff else [*uv, "ruff"]),
            "check",
            "--output-format",
            "sarif",
            "--output-file",
            str(out / "lint.sarif"),
            ".",
        ],
        "coverage": [*uv, "coverage", "run", "-m", "pytest"],
    }
    return py_cmds.get(step)


class LocalVerifier:
    """Runs the profile steps with the engineer's own node/npm or uv."""

    kind = "local"
    runs_in_place = True  # verify.py hands over the clone as `project`

    def __init__(self) -> None:
        self.warnings: list[str] = []

    def available(self) -> bool:
        return True  # per-step tools are checked when they are needed (E-H3-07 names the tool)

    def _run(self, cmd: list[str], cwd: Path, timeout: int) -> tuple[int | None, bytes, bytes]:
        try:
            p = subprocess.run(
                cmd,
                cwd=cwd,
                capture_output=True,
                timeout=timeout,
                check=False,
                stdin=subprocess.DEVNULL,
            )
            return p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired as exc:
            return None, exc.stdout or b"", exc.stderr or b""
        except OSError as exc:
            return 127, b"", str(exc).encode()

    def prepare(self, profile: dict[str, Any], project: Path, out_dir: Path, timeout: int) -> None:
        kind = _kind(profile)
        lock, pkg = (
            ("package-lock.json", "node_modules") if kind == "node" else ("uv.lock", ".venv")
        )
        if not needs_install(project, lock, pkg):
            return
        cmd = (
            [_tool("npm"), "ci", "--ignore-scripts"]
            if kind == "node"
            else [_tool("uv"), "sync", "--frozen"]
        )
        code, so, se = self._run(cmd, project, timeout)
        log = _write_log(out_dir, "prepare", so, se, attempt=_attempt_of(out_dir))
        if code != 0:
            why = f"timed out after {timeout} s" if code is None else f"exit {code}"
            where = str(out_dir / log) if log else "none"
            raise VerifierUnavailable(
                f"prepare failed, log {where[-180:]}: {why}",
                "E-H3-08",
                timed_out=code is None,
                exit_code=code,
            )
        record_install(project, lock, pkg)

    def run(
        self,
        profile: dict[str, Any],
        worktree: Path,
        out_dir: Path,
        with_coverage: bool,
        project: Path | None = None,
    ) -> VerifierResult:
        project = project or worktree
        pid = str(profile["id"])
        res = VerifierResult(pid, "sha256:" + hashlib.sha256(f"local:{pid}".encode()).hexdigest())
        steps: dict[str, Any] = profile["steps"]
        out_dir.mkdir(parents=True, exist_ok=True)
        kind = _kind(profile)
        if "prepare" in steps:
            self.prepare(profile, project, out_dir, int(steps["prepare"]["timeout_s"]))
        for name in [s for s in STEP_ORDER if s in steps]:
            if name == "coverage" and not with_coverage:
                continue
            spec = steps[name]
            report = spec.get("report")
            if report:
                with contextlib.suppress(OSError):
                    (out_dir / report).unlink(missing_ok=True)
            if name == "coverage" and kind == "node" and not _has_script(project, "coverage"):
                res.steps.append(
                    StepResult(
                        name, "skip", SKIP_EXIT, 0, None, None, "project has no coverage script"
                    )
                )
                continue
            cmd = local_commands(profile, name, worktree, out_dir)
            if cmd is None:
                res.steps.append(
                    StepResult(
                        name, "skip", None, 0, None, None, f"{name} tool not installed locally"
                    )
                )
                continue
            cwd = worktree if name in ("sast", "secrets") else project
            t0 = time.monotonic()
            code, so, se = self._run(cmd, cwd, int(spec["timeout_s"]))
            if name == "coverage" and code == 0:
                code = self._finish_coverage(kind, project, out_dir, cmd, int(spec["timeout_s"]))
            ms = int((time.monotonic() - t0) * 1000)
            log = _write_log(out_dir, name, so, se, attempt=_attempt_of(out_dir))
            rep = out_dir / report if report else None
            if rep and spec.get("parse") == "sarif" and rep.exists():
                compact_sarif(rep)
            rsha = sha256_file(rep) if rep and rep.exists() else None
            if code is None:
                res.steps.append(
                    StepResult(name, "fail", None, ms, rsha, "E-H3-06", f"{name} timed out", log)
                )
            elif code == 0:
                res.steps.append(StepResult(name, "pass", code, ms, rsha, log=log))
            else:
                err = "E-SEC-01" if name == "secrets" else STEP_CODE.get(name, "E-H3-01")
                res.steps.append(
                    StepResult(name, "fail", code, ms, rsha, err, f"{name} exit {code}", log)
                )
        return res

    def _finish_coverage(
        self, kind: str, project: Path, out_dir: Path, cmd: list[str], timeout: int
    ) -> int | None:
        """Second half of the coverage step: put the summary where the profile's report is."""
        if kind == "node":
            src = project / "coverage" / "coverage-summary.json"
            if not src.is_file():
                return 1
            shutil.copyfile(src, out_dir / "coverage-summary.json")
            return 0
        uv = cmd[: cmd.index("coverage")]
        code, _, _ = self._run(
            [*uv, "coverage", "json", "-o", str(out_dir / "coverage.json")], project, timeout
        )
        return code


def _has_script(project: Path, name: str) -> bool:
    try:
        data = json.loads((project / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool((data.get("scripts") or {}).get(name))
