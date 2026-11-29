"""bin/tsl-hook.cmd, the Windows launcher Claude Code uses when cmd.exe runs the hook command.

Like bin/tsl-hook it hands the whole decision, version check included, to `tsl hook-run <event>
--plugin-root <dir>`, so the update commands tsl still allows in a run during a version mismatch
(roadmap D4) are allowed here too; its own fail rules apply only when tsl is missing or dies.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import PLUGIN

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="cmd.exe launcher")

CMD = PLUGIN / "bin" / "tsl-hook.cmd"


def fake_tsl(bin_dir: Path, exit_code: int, answer: str) -> Path:
    """A tsl.cmd that records its arguments and stdin, prints `answer` and exits."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    log = bin_dir / "args.txt"
    (bin_dir / "tsl.cmd").write_text(
        "@echo off\r\n"
        f'echo %*> "{log}"\r\n'
        f'more > "{bin_dir / "stdin.txt"}"\r\n' + (f"echo {answer}\r\n" if answer else "") + f"exit /b {exit_code}\r\n",
        encoding="ascii",
    )
    return log


def run_cmd(tmp_path: Path, bin_dir: Path, cwd: Path) -> str:
    data = {"session_id": "t1", "cwd": str(cwd), "tool_name": "Write", "hook_event_name": "PreToolUse"}
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "CLAUDE_PLUGIN_ROOT": str(PLUGIN),
        "USERPROFILE": str(tmp_path / "profile"),
    }
    p = subprocess.run(
        ["cmd", "/c", str(CMD), "pre-tool"],
        input=json.dumps(data),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )
    return p.stdout.strip()


def test_the_decision_is_tsls_hook_run(tmp_path: Path) -> None:
    log = fake_tsl(tmp_path / "bin", 0, '{"from": "tsl"}')
    out = run_cmd(tmp_path, tmp_path / "bin", tmp_path)
    assert out == '{"from": "tsl"}'
    # The root is quoted (it may hold spaces): cmd.exe's %* keeps the quotes.
    assert log.read_text().strip() == f'hook-run pre-tool --plugin-root "{PLUGIN}"'


def test_a_tsl_that_dies_in_a_run_is_denied(tmp_path: Path) -> None:
    comp = tmp_path / "companion"
    (comp / "runs" / "active").mkdir(parents=True)
    (comp / "tsl.yaml").write_text("schema: tsl-config.v1\n", encoding="utf-8")
    (comp / "runs" / "active" / "A-1__wf.lock").write_text("{}", encoding="utf-8")
    fake_tsl(tmp_path / "bin", 2, "")  # an older tsl: no hook-run
    hso = json.loads(run_cmd(tmp_path, tmp_path / "bin", comp))["hookSpecificOutput"]
    assert hso["permissionDecision"] == "deny"
    assert "exited with status 2" in hso["permissionDecisionReason"]
