"""tsl doctor (SDD-04 §6.3)."""

from __future__ import annotations

import platform
import re
import shutil
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

from tsl.core.clock import parse_iso
from tsl.core.errors import UPDATE_HINT, TslError
from tsl.core.repo import find_root
from tsl.core.runtime import Runtime


def _chk(cid: str, status: str, detail: str = "", fix: str = "") -> dict[str, str]:
    return {"id": cid, "status": status, "detail": detail, "fix": fix}


def _scanner_check() -> dict[str, str]:
    """Local verifier scanners: gitleaks, semgrep and its rule set (all required)."""
    import os

    from tsl.harness import local_verifier as lv

    off = bool(os.environ.get("TSL_NO_TOOL_DOWNLOAD"))
    td = lv.TOOLS_DIR
    gl = "exe" if sys.platform == "win32" else ""
    sg = "semgrep.exe" if sys.platform == "win32" else "semgrep"
    have = {
        "gitleaks": bool(
            shutil.which("gitleaks")
            or (
                td / f"gitleaks-{lv.GITLEAKS_VERSION}" / ("gitleaks." + gl if gl else "gitleaks")
            ).is_file()
        ),
        "semgrep": bool(
            shutil.which("semgrep") or (td / f"semgrep-{lv.SEMGREP_VERSION}" / "bin" / sg).is_file()
        ),
        "semgrep rules": bool(
            os.environ.get("TSL_SEMGREP_CONFIG") or (td / "semgrep" / "default.yml").is_file()
        ),
    }
    state = {
        k: "present" if v else ("blocked by TSL_NO_TOOL_DOWNLOAD" if off else "will be fetched")
        for k, v in have.items()
    }
    blocked = any(not v for v in have.values()) and off
    return _chk(
        "verifier-scanners",
        "warn" if blocked else "pass",
        ", ".join(f"{k}: {v}" for k, v in state.items()),
        "Unset TSL_NO_TOOL_DOWNLOAD, or install gitleaks and semgrep (both scans are required)",
    )


def _recovery_checks(rt: Runtime, comp: Any, git: Any) -> list[dict[str, str]]:
    """D2: a companion sync a killed command left half-finished, and this user's stuck runs."""
    from tsl.gitops.git import STALE_GIT_LOCK_S, GitError
    from tsl.identity.me import cached_me
    from tsl.state.stuck import stuck

    out: list[dict[str, str]] = []
    mine = [st for st in _open_states(comp) if st.get("owner_pseudonym")]
    who = (cached_me(rt) or {}).get("pseudonym")
    mine = [st for st in mine if who and st["owner_pseudonym"] == who]
    fix = (
        f"/truminds:resume {mine[0]['run_id']} repairs it"
        if mine
        else "tsl state resume <run_id> repairs it"
    )
    try:
        left = git.leftovers()
    except GitError as exc:
        left = {"rebase": None, "index_lock_age_s": None}
        out.append(_chk("companion-sync", "fail", exc.detail, "Check the companion clone"))
    age = left["index_lock_age_s"]
    if left["rebase"]:
        out.append(
            _chk(
                "companion-sync",
                "fail",
                f"a companion sync (git rebase of {left['rebase']}) did not finish",
                fix,
            )
        )
    elif isinstance(age, float) and age > STALE_GIT_LOCK_S:
        out.append(_chk("companion-sync", "fail", f"a git lock left {int(age)} s ago", fix))
    else:
        out.append(_chk("companion-sync", "pass"))
    now = rt.clock()
    for st in mine:
        try:
            got = stuck(comp.root, st["run_id"], st, now, comp.config.gates.stuck_after_min)
        except (OSError, ValueError):
            got = None
        if got:
            out.append(
                _chk(
                    f"run-progress-{st['run_id']}",
                    "warn",
                    f"{st['ticket']}: no progress since {got['since']} ({got['minutes']} min, "
                    f"{got['phase']})",
                    f"If its session is gone: {got['command']}; to stop it: {got['cancel']}",
                )
            )
    return out


def _open_states(comp: Any) -> list[dict[str, Any]]:
    import json

    out: list[dict[str, Any]] = []
    for p in sorted(comp.path("runs").glob("run_*/state.json")):
        try:
            st = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(st, dict) and st.get("status") not in ("COMPLETED", None):
            out.append(st)
    return out


EXPIRED = "your sign-in has expired or was revoked"


def _live_login(rt: Runtime, cid: str, unreachable: str) -> dict[str, str]:
    """Ask the service whether it accepts this laptop's sign-in. A saved token is not enough: it
    may have expired or been revoked. On a 401 the token is refreshed once, as fetch_me does (for
    GitHub that deletes a token GitHub rejects). ``unreachable`` is the status when the service or
    the provider cannot be reached: warn for plain doctor, fail for --run."""
    from tsl.insights.client import InsightsUnavailable

    try:
        tok = rt.token()
    except TslError as exc:
        return _chk(cid, "fail", f"no saved sign-in ({exc.message})", "tsl login")
    try:
        res = rt.insights.get_me(tok)
        if res.status == 401:
            try:
                tok = rt.identity().silent_token(force_refresh=True)
            except TslError as exc:
                if exc.code == "E-AUTH-01":
                    return _chk(cid, "fail", EXPIRED, "tsl login")
                return _chk(cid, unreachable, exc.message, "Repeat in a minute")
            res = rt.insights.get_me(tok)
    except InsightsUnavailable as exc:
        return _chk(cid, unreachable, f"service not reachable ({exc})", "Repeat in a minute")
    if res.status == 200:
        return _chk(cid, "pass", f"provider {rt.org.provider}")
    if res.status == 401:
        return _chk(cid, "fail", EXPIRED, "tsl login")
    if res.status == 403:
        return _chk(
            cid, "fail", "signed in, but no Truminds role yet", "Ask an admin to grant you a role"
        )
    return _chk(cid, unreachable, f"the service answered HTTP {res.status}", "Repeat in a minute")


def _run_checks(rt: Runtime, cwd: Path) -> list[dict[str, str]]:
    """Run-readiness checks (tsl doctor --run): everything that has stopped real runs part-way.
    Live: the service must accept this laptop's sign-in and key, clones must match GitHub."""
    from tsl.gitops.git import Git, GitError
    from tsl.identity.keys import active_info, wake_service

    checks: list[dict[str, str]] = []
    url = rt.org.service_url
    awake = wake_service(rt)
    checks.append(
        _chk(
            "service-awake",
            "pass" if awake else "fail",
            url if awake else f"{url} did not answer within a minute",
            f"Open {url} in a browser, wait for it to load, then repeat",
        )
    )
    if awake:
        # The service may have been asleep during plain doctor's login check: ask again now.
        checks.append(_live_login(rt, "sign-in-live", unreachable="fail"))
        info = active_info(rt) or {}
        try:
            # Read the service's copy, not a local cache: approvals are verified against it.
            mine = rt.insights.get_key(rt.token(), str(info.get("key_id")))
            ok = mine.status == 200
            checks.append(
                _chk(
                    "key-registered",
                    "pass" if ok else "fail",
                    str(info.get("key_id"))
                    if ok
                    else "your signing key is not registered on the service",
                    "tsl login",
                )
            )
        except Exception as exc:
            checks.append(_chk("key-registered", "fail", type(exc).__name__, "tsl login"))
    if getattr(rt.verifier, "kind", "") == "local":
        missing = [t for t in ("git", "node", "npm", "uv") if shutil.which(t) is None]
        checks.append(
            _chk(
                "verifier-local",
                "pass" if "git" not in missing and len(missing) < 3 else "warn",
                "missing: " + ", ".join(missing) if missing else "",
                "Install node + npm (Node projects) or uv (Python projects)",
            )
        )
        checks.append(_scanner_check())
    else:
        checks.append(
            _chk(
                "docker-running",
                "pass" if rt.verifier.available() else "fail",
                "",
                "Start Docker Desktop and wait for 'Engine running' (code steps need it)",
            )
        )
    root = find_root(cwd)
    if root is None:
        checks.append(
            _chk(
                "companion",
                "fail",
                f"{cwd} is not a companion repo (no tsl.yaml)",
                "cd into your companion repo",
            )
        )
        return checks
    from tsl.core.repo import Companion

    comp = Companion(root)
    git = Git(root)
    attrs = root / ".gitattributes"
    lf = attrs.is_file() and "eol=lf" in attrs.read_text(encoding="utf-8", errors="replace")
    checks.append(
        _chk(
            "line-endings",
            "pass" if lf else "fail",
            ".gitattributes keeps LF" if lf else ".gitattributes with eol=lf is missing",
            "Add a .gitattributes file containing '* text=auto eol=lf', commit and push",
        )
    )
    unmerged = git.run("diff", "--name-only", "--diff-filter=U", check=False).stdout.split()
    checks.append(
        _chk(
            "no-conflicts",
            "fail" if unmerged else "pass",
            f"conflicted: {unmerged[0]}" if unmerged else "",
            f"Keep GitHub's version: git checkout HEAD -- {unmerged[0]}" if unmerged else "",
        )
    )
    edited = git.run("status", "--porcelain", "--untracked-files=no", check=False).stdout.split(
        "\n"
    )
    edited = [line[3:] for line in edited if line.strip() and not line.startswith("UU")]
    checks.append(
        _chk(
            "no-local-edits",
            "warn" if edited else "pass",
            f"uncommitted edits: {', '.join(edited[:3])}" if edited else "",
            "Never edit runs/ files by hand; discard with git checkout HEAD -- <file>",
        )
    )
    stashed = git.run("stash", "list", check=False).stdout.strip()
    checks.append(
        _chk(
            "no-leftover-stash",
            "warn" if stashed else "pass",
            stashed.splitlines()[0] if stashed else "",
            "Inspect with git stash show -p; drop it with git stash drop when it is not needed",
        )
    )
    checks += _recovery_checks(rt, comp, git)
    branches = {r.name: r.default_branch for r in comp.config.product_repos}
    for name, path in comp.local_paths().items():
        cid = f"product-{name}"
        if not (path / ".git").exists():
            checks.append(
                _chk(cid, "fail", f"{path} is not a git clone", "Fix the path in .tsl/local.yaml")
            )
            continue
        pg = Git(path)
        branch = branches.get(name, "main")
        try:
            pg.fetch()
            head, remote = pg.out("rev-parse", "HEAD"), pg.out("rev-parse", f"origin/{branch}")
        except GitError as exc:
            checks.append(_chk(cid, "fail", str(exc), "Check access to the product repo"))
            continue
        same = head == remote
        checks.append(
            _chk(
                cid,
                "pass" if same else "fail",
                f"at origin/{branch} {remote[:7]}"
                if same
                else f"{path} is at {head[:7]}, origin/{branch} is {remote[:7]}",
                f"git -C {path} checkout {branch}; git -C {path} pull",
            )
        )
    try:
        from tsl.context.freshness import status

        st = status(rt, comp, fetch=True)
        checks.append(
            _chk(
                "pack-fresh",
                "pass" if st["state"] == "fresh" else "fail",
                f"context pack {st['state']}",
                "tsl context build, review the sections, tsl context sign",
            )
        )
    except TslError as exc:
        checks.append(_chk("pack-fresh", "fail", exc.message, exc.next))
    return checks


def doctor(
    rt: Runtime, plugin_version: str | None, cwd: Path, run: bool = False
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    checks: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    checks.append(
        _chk(
            "python",
            "pass" if sys.version_info[:2] == (3, 12) else "fail",
            platform.python_version(),
            "Install Python 3.12",
        )
    )
    checks.append(
        _chk(
            "uv", "pass" if shutil.which("uv") or shutil.which("pipx") else "fail", "", "Install uv"
        )
    )
    git_ok, gv = False, ""
    if shutil.which("git"):
        out = subprocess.run(
            ["git", "--version"], capture_output=True, text=True, check=False
        ).stdout
        m = re.search(r"(\d+)\.(\d+)", out)
        gv = out.strip()
        git_ok = m is not None and (int(m.group(1)), int(m.group(2))) >= (2, 40)
    checks.append(_chk("git", "pass" if git_ok else "fail", gv, "Install git 2.40 or later"))
    if getattr(rt.verifier, "kind", "") != "local":
        checks.append(
            _chk(
                "docker",
                "pass" if rt.verifier.available() else "warn",
                "",
                "Start Docker (needed for H3 verifier containers)",
            )
        )
    want = plugin_version
    if want is None:
        try:
            want = rt.plugin_version()
        except TslError:
            want = None
    if want is None:
        checks.append(
            _chk("version", "warn", "plugin not found", "Open a Claude Code session once")
        )
    else:
        checks.append(
            _chk(
                "version",
                "pass" if want == rt.tsl_version else "fail",
                f"tsl {rt.tsl_version}, plugin {want}",
                UPDATE_HINT,
            )
        )
    try:
        rt.keystore.get("doctor-probe")
        checks.append(_chk("keychain", "pass"))
    except TslError:
        checks.append(_chk("keychain", "fail", "no allowed keyring backend", "See SDD-07 §4.3"))
    service_up = rt.insights.health()
    checks.append(_chk("service", "pass" if service_up else "warn", "", "Check the network"))
    if service_up:
        checks.append(_live_login(rt, "login", unreachable="warn"))
    else:
        try:
            rt.token()
            checks.append(
                _chk(
                    "login",
                    "warn",
                    "sign-in saved, but the service is not reachable to confirm it",
                    "Open the portal URL to wake the service, then repeat",
                )
            )
        except TslError as exc:
            checks.append(_chk("login", "fail", f"no saved sign-in ({exc.message})", "tsl login"))
    from tsl.identity.keys import active_info, load_signer

    info = active_info(rt)
    try:
        load_signer(rt)
        exp = parse_iso(str((info or {}).get("expires_at")))
        if exp - rt.clock() < timedelta(days=14):
            checks.append(_chk("key", "warn", "key expires within 14 days", "tsl keys rotate"))
        else:
            checks.append(_chk("key", "pass", str((info or {}).get("key_id"))))
    except TslError as exc:
        checks.append(_chk("key", "fail", exc.code, "tsl login"))
    stats = rt.outbox().stats()
    age = rt.outbox().oldest_pending_age()
    blocked = stats["auth_blocked"]
    ok = stats["dead"] == 0 and not blocked and (age is None or age < timedelta(hours=24))
    checks.append(
        _chk(
            "outbox",
            "pass" if ok else "warn",
            f"{stats['pending']} pending"
            + (f" ({blocked} waiting on login)" if blocked else "")
            + f", {stats['dead']} dead",
            "tsl login" if blocked else "tsl events flush",
        )
    )
    from tsl.approvals import ide_questions

    missed = ide_questions.recent_failures(rt.home.root)
    if missed:  # shown only when a hook could not record an IDE question (B2)
        checks.append(
            _chk(
                "ide-questions",
                "warn",
                f"{len(missed)} IDE question records missed in 7 days, last "
                f"{missed[-1].get('ts')} ({missed[-1].get('error')}); their wait may be wrong",
                "Ask the question again; report it if this repeats",
            )
        )
    root = find_root(cwd)
    if root is not None:
        from tsl.core.repo import Companion

        try:
            comp = Companion(root)
            _ = comp.config
            from tsl.context.freshness import status

            st = status(rt, comp, fetch=False)
            checks.append(
                _chk(
                    "repo",
                    "pass" if st["state"] == "fresh" else "warn",
                    f"pack {st['state']}",
                    "tsl context build, then tsl context sign",
                )
            )
        except TslError as exc:
            checks.append(_chk("repo", "fail", exc.message, "tsl validate tsl.yaml"))
    if run:
        checks += _run_checks(rt, cwd)
    warnings.append({"code": "E-ENV-02", "message": "Full-disk encryption cannot be confirmed."})
    data = {"checks": checks}
    failed = [c for c in checks if c["status"] == "fail"]
    if failed:
        raise TslError(
            "E-ENV-01", item=failed[0]["id"], data=data, next=failed[0]["fix"] or "tsl doctor"
        )
    return data, warnings
