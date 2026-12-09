"""H3 verifier on the engineer's own machine (issue #66). The default; Docker is an opt-in fallback.

Same steps, exit-code handling and report files as DockerVerifier. Like Docker's /cache/w, the
steps run in a private, persistent workspace (~/.truminds/cache/verify/<hash of the clone
path>/w), never in the engineer's clone: each run syncs the clean source export into it (stale
files are deleted), keeping node_modules and .venv so `prepare` reinstalls only when the lock
file changed (hash in node_modules/.tsl-lock-hash or .venv/.tsl-lock-hash). Generated files
(dist/, coverage/, snapshots) stay in the workspace. The secrets and SAST scanners run on the
source export. Both scanners are required. gitleaks is fetched once (pinned, sha256-checked) into
~/.truminds/tools when it is not on PATH; semgrep (pinned, via `uv tool install`) and its default
rule set (semgrep.dev/c/p/default) are fetched the same way. A scanner that still can't be had
pauses the run as an environment problem (E-H3-07); it is never skipped.
Project tools run with a timeout that kills the whole process tree.
This runs the model's code with the engineer's own access; the PR review is the control.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import FIRST_EXCEPTION, Future, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

from tsl.core.hashing import sha256_file
from tsl.harness.verifier import (
    LOG_MAX_BYTES,
    SKIP_EXIT,
    STEP_CODE,
    STEP_ORDER,
    StepResult,
    VerifierResult,
    VerifierUnavailable,
    _attempt_of,
    _sarif_path,
    _write_log,
    compact_sarif,
)

HASH_FILE = ".tsl-lock-hash"
# Checks that run at the same time on the engineer's machine.
MAX_PARALLEL_CHECKS = 3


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
CACHE_DIR = Path.home() / ".truminds" / "cache" / "verify"
KEEP_IN_WORKSPACE = ("node_modules", ".venv")


def workspace_for(key_path: Path, cache_dir: Path | None = None) -> Path:
    """The persistent workspace of one repo, keyed by its clone path (hashed, never written to)."""
    key = hashlib.sha256(str(key_path.resolve()).encode("utf-8")).hexdigest()[:16]
    return (cache_dir or CACHE_DIR) / key / "w"


def _same_file(s: Path, d: Path) -> bool:
    try:
        a, b = s.stat(), d.stat()
    except OSError:
        return False
    return d.is_file() and a.st_size == b.st_size and a.st_mtime_ns == b.st_mtime_ns


def sync_workspace(src: Path, w: Path) -> None:
    """Make `w` match the source export: copy all files, delete the rest, keep the packages."""
    w.mkdir(parents=True, exist_ok=True)
    for root, dirs, files in os.walk(src):
        rel = Path(root).relative_to(src)
        dest = w / rel
        dest.mkdir(parents=True, exist_ok=True)
        for f in files:
            sp, dp = Path(root) / f, dest / f
            if _same_file(sp, dp):
                continue  # export_source keeps mtimes, so an unchanged file is not copied again
            shutil.copy2(sp, dp)
        want = set(dirs) | set(files)
        top = rel == Path()
        for child in list(dest.iterdir()):
            if child.name in want or (top and child.name in KEEP_IN_WORKSPACE):
                continue
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child, ignore_errors=True)
            else:
                with contextlib.suppress(OSError):
                    child.unlink()
        for d in dirs:  # a file in w where the source has a directory
            if (dest / d).exists() and not (dest / d).is_dir():
                (dest / d).unlink()
                (dest / d).mkdir()
        for f in files:  # a directory in w where the source has a file
            if (dest / f).is_dir():
                shutil.rmtree(dest / f, ignore_errors=True)
                shutil.copy2(Path(root) / f, dest / f)


def eslint_json_to_sarif(data: Any) -> dict[str, Any]:
    """Minimal SARIF 2.1.0 from `eslint -f json` output (a list of file results)."""
    results: list[dict[str, Any]] = []
    for f in data if isinstance(data, list) else []:
        uri = Path(str(f.get("filePath", ""))).as_posix()
        for m in f.get("messages") or []:
            res: dict[str, Any] = {
                "ruleId": m.get("ruleId") or "eslint",
                "level": "error" if m.get("severity") == 2 else "warning",
                "message": {"text": str(m.get("message", ""))},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri},
                            "region": {
                                "startLine": m.get("line") or 1,
                                "startColumn": m.get("column") or 1,
                            },
                        }
                    }
                ],
            }
            results.append(res)
    return {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [{"tool": {"driver": {"name": "ESLint"}}, "results": results}],
    }


def relativise_sarif(path: Path, roots: list[Path]) -> None:
    """Rewrite absolute file URIs under any of `roots` to repo-relative paths. Never raises."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        for run in doc.get("runs") or []:
            bases = run.get("originalUriBaseIds") or {}
            for r in run.get("results") or []:
                for loc in r.get("locations") or []:
                    art = (loc.get("physicalLocation") or {}).get("artifactLocation")
                    if not isinstance(art, dict) or not art.get("uri"):
                        continue
                    loc_one = {"physicalLocation": {"artifactLocation": art}}
                    new = str(art["uri"])
                    for root in roots:
                        new = _sarif_path(loc_one, bases, str(root))
                        if not (new.startswith("/") or re.match(r"^[A-Za-z]:/", new)):
                            break
                    art["uri"] = new
                    art.pop("uriBaseId", None)
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, AttributeError, TypeError):
        return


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
    against its sha256 (the Docker image had it). None when it can't be had: local_commands then
    raises E-H3-07 (the run pauses)."""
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


SEMGREP_VERSION = "1.188.0"
SEMGREP_RULES_URL = "https://semgrep.dev/c/p/default"


def _downloads_off() -> bool:
    return bool(os.environ.get("TSL_NO_TOOL_DOWNLOAD"))


def semgrep_path(tools_dir: Path | None = None) -> str | None:
    """semgrep on PATH, else the pinned release installed once with `uv tool install` under
    ~/.truminds/tools/semgrep-<ver>. None when it can't be had."""
    found = _which("semgrep")
    if found:
        return found
    base = (tools_dir or TOOLS_DIR) / f"semgrep-{SEMGREP_VERSION}"
    target = base / "bin" / ("semgrep.exe" if os.name == "nt" else "semgrep")
    if target.is_file():
        return str(target)
    uv = _which("uv")
    if _downloads_off() or not uv:
        return None
    env = {**os.environ, "UV_TOOL_DIR": str(base / "tools"), "UV_TOOL_BIN_DIR": str(base / "bin")}
    try:
        base.mkdir(parents=True, exist_ok=True)
        code, _, _ = run_tree(
            [uv, "tool", "install", f"semgrep=={SEMGREP_VERSION}"], base, 600, env=env
        )
    except (VerifierUnavailable, OSError):
        return None
    return str(target) if code == 0 and target.is_file() else None


def semgrep_rules(tools_dir: Path | None = None) -> str | None:
    """The semgrep rule set: TSL_SEMGREP_CONFIG, else the cached default rules, else fetched once
    from the same source the Docker image uses. None when it can't be had."""
    cfg = os.environ.get("TSL_SEMGREP_CONFIG")
    if cfg:
        return cfg
    target = (tools_dir or TOOLS_DIR) / "semgrep" / "default.yml"
    with contextlib.suppress(OSError):
        if target.is_file() and target.stat().st_size > 0:
            return str(target)
    if _downloads_off():
        return None
    part = target.with_name(target.name + ".part")
    try:
        import yaml

        target.parent.mkdir(parents=True, exist_ok=True)
        _download(SEMGREP_RULES_URL, part)
        doc = yaml.safe_load(part.read_text(encoding="utf-8"))
        if not (isinstance(doc, dict) and isinstance(doc.get("rules"), list) and doc["rules"]):
            return None
        os.replace(part, target)
    except (OSError, ValueError, yaml.YAMLError):  # network, bad file
        return None
    finally:
        with contextlib.suppress(OSError):
            part.unlink()
    return str(target)


def _need(tool: str, found: str | None, version: str, why: str = "") -> str:
    if found:
        return found
    reason = "downloads are off (TSL_NO_TOOL_DOWNLOAD)" if _downloads_off() else "not found"
    raise VerifierUnavailable(
        f"{tool} is not available: {why or reason}. Install it ({tool.split()[0]} {version}) "
        "or allow the one-time download (unset TSL_NO_TOOL_DOWNLOAD)",
        "E-H3-07",
    )


def _eslint_cmd(w: Path, out: Path) -> list[str]:
    """eslint with the project's SARIF formatter when it has one; otherwise JSON output, which
    LocalVerifier converts to SARIF after the step (the exit code still decides)."""
    base = [_tool("npx"), "--no-install", "eslint", "."]
    fmt = w / "node_modules" / SARIF_FORMATTER / "sarif.js"
    if fmt.is_file():
        return [*base, "-f", str(fmt), "-o", str(out / "lint.sarif")]
    return [*base, "-f", "json", "-o", str(out / "lint.json")]


def local_commands(profile: dict[str, Any], step: str, src: Path, out: Path) -> list[str] | None:
    """argv for one step (None only for a step with no command, e.g. one the profile lacks).

    Raises VerifierUnavailable (E-H3-07) when a required tool, including gitleaks, semgrep or its
    rules, is missing. Mirrors the profile commands."""
    kind = _kind(profile)
    if step == "secrets":
        g = _need("gitleaks", gitleaks_path(), GITLEAKS_VERSION)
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
        s = _need("semgrep", semgrep_path(), SEMGREP_VERSION)
        cfg = _need("semgrep rules", semgrep_rules(), SEMGREP_VERSION)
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


def _tail(f: Any) -> bytes:
    f.flush()
    size = f.seek(0, os.SEEK_END)
    f.seek(max(0, size - LOG_MAX_BYTES))
    return bytes(f.read())


def _kill_tree(p: subprocess.Popen[bytes]) -> None:
    if sys.platform == "win32":  # sys.platform (not os.name) so mypy checks each branch per OS
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(p.pid)],
                capture_output=True,
                timeout=15,
                check=False,
            )
    else:
        with contextlib.suppress(OSError):
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    with contextlib.suppress(OSError):
        p.kill()


class Children:
    """The process trees a verify round has running, so an error or Ctrl+C can kill them all.
    After stop(), a check that starts late is killed as soon as it starts."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._live: set[subprocess.Popen[bytes]] = set()
        self._stopped = False

    def add(self, p: subprocess.Popen[bytes]) -> None:
        with self._lock:
            self._live.add(p)
            stopped = self._stopped
        if stopped:
            _kill_tree(p)

    def discard(self, p: subprocess.Popen[bytes]) -> None:
        with self._lock:
            self._live.discard(p)

    def stop(self) -> None:
        with self._lock:
            self._stopped = True
            live = list(self._live)
        for p in live:
            _kill_tree(p)


def run_tree(
    cmd: list[str],
    cwd: Path,
    timeout: int,
    env: dict[str, str] | None = None,
    children: Children | None = None,
) -> tuple[int | None, bytes, bytes]:
    """Run `cmd`; on timeout kill the whole process tree. Output goes through temp files (a
    grandchild holding a pipe would block the read). Returns (code or None on timeout, out, err),
    each the last LOG_MAX_BYTES. Raises VerifierUnavailable (E-H3-07) when it cannot start.
    `children` tracks the running process so the round can kill it early."""
    with tempfile.TemporaryFile() as fo, tempfile.TemporaryFile() as fe:
        try:
            p = subprocess.Popen(
                cmd,
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=fo,
                stderr=fe,
                start_new_session=os.name != "nt",
            )
        except OSError as exc:
            raise VerifierUnavailable(
                f"could not start {Path(cmd[0]).name}: {exc}", "E-H3-07"
            ) from exc
        code: int | None
        if children is not None:
            children.add(p)
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(p)
            with contextlib.suppress(subprocess.TimeoutExpired):
                p.wait(timeout=15)
            code = None
        finally:
            if children is not None:
                children.discard(p)
        return code, _tail(fo), _tail(fe)


class LocalVerifier:
    """Runs the profile steps with the engineer's own node/npm or uv, in a private workspace."""

    kind = "local"

    def __init__(self, cache_dir: Path | None = None) -> None:
        self.warnings: list[str] = []
        self.cache_dir = cache_dir
        self.children = Children()

    def available(self) -> bool:
        return True  # per-step tools are checked when they are needed (E-H3-07 names the tool)

    def _run(self, cmd: list[str], cwd: Path, timeout: int) -> tuple[int | None, bytes, bytes]:
        return run_tree(cmd, cwd, timeout, children=self.children)

    def prepare(self, profile: dict[str, Any], w: Path, out_dir: Path, timeout: int) -> None:
        kind = _kind(profile)
        lock, pkg = (
            ("package-lock.json", "node_modules") if kind == "node" else ("uv.lock", ".venv")
        )
        if not needs_install(w, lock, pkg):
            return
        cmd = (
            [_tool("npm"), "ci", "--ignore-scripts"]
            if kind == "node"
            else [_tool("uv"), "sync", "--frozen"]
        )
        code, so, se = self._run(cmd, w, timeout)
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
        record_install(w, lock, pkg)

    def run(
        self,
        profile: dict[str, Any],
        worktree: Path,
        out_dir: Path,
        with_coverage: bool,
        key_path: Path | None = None,
    ) -> VerifierResult:
        """`worktree` is the source export. `key_path` (the clone) only names the workspace via
        its hash; it is never used as a cwd or written."""
        w = workspace_for(key_path or worktree, self.cache_dir)
        pid = str(profile["id"])
        res = VerifierResult(pid, "sha256:" + hashlib.sha256(f"local:{pid}".encode()).hexdigest())
        steps: dict[str, Any] = profile["steps"]
        out_dir.mkdir(parents=True, exist_ok=True)
        kind = _kind(profile)
        self.children = Children()
        sync_workspace(worktree, w)
        if "prepare" in steps:
            self.prepare(profile, w, out_dir, int(steps["prepare"]["timeout_s"]))
        # Plan every step first (in STEP_ORDER, so reports are deterministic; missing tools raise
        # here, before anything runs), then run the independent ones at the same time.
        plan: list[tuple[str, dict[str, Any], list[str], Path]] = []
        done: dict[str, StepResult] = {}
        for name in [s for s in STEP_ORDER if s in steps]:
            if name == "coverage" and not with_coverage:
                continue
            spec = steps[name]
            report = spec.get("report")
            if report:
                with contextlib.suppress(OSError):
                    (out_dir / report).unlink(missing_ok=True)
            if name == "coverage" and kind == "node" and not _has_script(w, "coverage"):
                done[name] = StepResult(
                    name, "skip", SKIP_EXIT, 0, None, None, "project has no coverage script"
                )
                continue
            scan = name in ("sast", "secrets")
            cmd = local_commands(profile, name, worktree if scan else w, out_dir)
            if cmd is None:  # a step with no local command; sast/secrets raise instead
                done[name] = StepResult(
                    name, "skip", None, 0, None, None, f"{name} tool not installed locally"
                )
                continue
            plan.append((name, spec, cmd, worktree if scan else w))
        # Dependencies. Everything that reads or writes the workspace waits for what writes it: a
        # node test reads dist/ and is skipped when the build fails; node lint scans the files
        # the build and the tests write (dist/, emitted .js, coverage/), so it runs after both;
        # python's test and compileall write the same __pycache__ files (on Windows a .pyc in use
        # cannot be replaced). The scans read the worktree and run beside the build. Coverage
        # re-runs the tests in the same workspace, so it goes last.
        deps: dict[str, list[str]] = {"test": ["build"]}
        if kind == "node":
            deps["lint"] = ["build", "test"]
        needs_build = {"test", "coverage"} if kind == "node" else set()
        main = [p for p in plan if p[0] != "coverage"]
        late = [p for p in plan if p[0] == "coverage"]
        # The build takes the first worker and the scans the next; a check that waits is
        # submitted after what it waits for, so it never holds a worker its dependency needs.
        main.sort(key=lambda p: (p[0] != "build", p[0] in deps))

        def one(item: tuple[str, dict[str, Any], list[str], Path]) -> StepResult:
            name, spec, cmd, cwd = item
            return self._run_step(name, spec, cmd, cwd, kind, w, worktree, out_dir)

        def gated(item: Any, build: StepResult | None) -> StepResult:
            if build is not None and build.status == "fail" and item[0] in needs_build:
                return StepResult(
                    item[0], "skip", None, 0, None, None, "skipped because build failed"
                )
            return one(item)

        def after(item: Any, first: dict[str, Future[StepResult]]) -> StepResult:
            got = {n: f.result() for n, f in first.items()}
            return gated(item, got.get("build"))

        if main:
            # A few at a time: the per-step timeouts were sized for one check at a time, and
            # semgrep is heavy.
            pool = ThreadPoolExecutor(max_workers=min(len(main), MAX_PARALLEL_CHECKS))
            try:
                futs: dict[str, Future[StepResult]] = {}
                for item in main:
                    first = {n: futs[n] for n in deps.get(item[0], []) if n in futs}
                    futs[item[0]] = pool.submit(after, item, first)
                # The first error comes back at once, not after the checks submitted before it.
                wait(futs.values(), return_when=FIRST_EXCEPTION)
                failed = [f for f in futs.values() if f.done() and f.exception() is not None]
                if failed:
                    failed[0].result()  # raises it
                for name, fut in futs.items():
                    done[name] = fut.result()
            except BaseException:
                # An error or Ctrl+C comes back now: checks not yet started never start, and
                # the running process trees are killed.
                pool.shutdown(wait=False, cancel_futures=True)
                self.children.stop()
                raise
            pool.shutdown()
        for item in late:
            done[item[0]] = gated(item, done.get("build"))
        res.steps = [done[n] for n in STEP_ORDER if n in done]
        return res

    def _run_step(
        self,
        name: str,
        spec: dict[str, Any],
        cmd: list[str],
        cwd: Path,
        kind: str,
        w: Path,
        worktree: Path,
        out_dir: Path,
    ) -> StepResult:
        report = spec.get("report")
        t0 = time.monotonic()
        code, so, se = self._run(cmd, cwd, int(spec["timeout_s"]))
        if name == "coverage" and code == 0:
            code = self._finish_coverage(kind, w, out_dir, cmd, int(spec["timeout_s"]))
        if name == "lint":
            self._finish_lint(out_dir, [w, worktree])
        if name == "sast" and report and (out_dir / report).is_file():
            # Semgrep reports the absolute paths it scanned: made repo-relative like lint's,
            # so H3 (verify._sast_in_change) and reviewers' cites read the paths Docker gives.
            relativise_sarif(out_dir / report, [worktree])
        ms = int((time.monotonic() - t0) * 1000)
        log = _write_log(out_dir, name, so, se, attempt=_attempt_of(out_dir))
        rep = out_dir / report if report else None
        if rep and spec.get("parse") == "sarif" and rep.exists():
            compact_sarif(rep)
        rsha = sha256_file(rep) if rep and rep.exists() else None
        if code is None:
            return StepResult(name, "fail", None, ms, rsha, "E-H3-06", f"{name} timed out", log)
        if code == 0:
            return StepResult(name, "pass", code, ms, rsha, log=log)
        err = "E-SEC-01" if name == "secrets" else STEP_CODE.get(name, "E-H3-01")
        return StepResult(name, "fail", code, ms, rsha, err, f"{name} exit {code}", log)

    def _finish_lint(self, out_dir: Path, roots: list[Path]) -> None:
        """eslint JSON -> SARIF (no formatter), then absolute paths -> repo-relative."""
        j = out_dir / "lint.json"
        if j.is_file():
            try:
                data = json.loads(j.read_text(encoding="utf-8"))
                (out_dir / "lint.sarif").write_text(
                    json.dumps(eslint_json_to_sarif(data)), encoding="utf-8"
                )
            except (OSError, ValueError):
                pass
            with contextlib.suppress(OSError):
                j.unlink()
        sarif = out_dir / "lint.sarif"
        if sarif.is_file():
            relativise_sarif(sarif, roots)

    def _finish_coverage(
        self, kind: str, w: Path, out_dir: Path, cmd: list[str], timeout: int
    ) -> int | None:
        """Second half of the coverage step: put the summary where the profile's report is."""
        if kind == "node":
            src = w / "coverage" / "coverage-summary.json"
            if not src.is_file():
                return 1
            shutil.copyfile(src, out_dir / "coverage-summary.json")
            return 0
        uv = cmd[: cmd.index("coverage")]
        code, _, _ = self._run(
            [*uv, "coverage", "json", "-o", str(out_dir / "coverage.json")], w, timeout
        )
        return code


def _has_script(project: Path, name: str) -> bool:
    try:
        data = json.loads((project / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool((data.get("scripts") or {}).get(name))
