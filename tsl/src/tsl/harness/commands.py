"""Shell command shapes H7 needs: safe environment prefixes and read-only commands (SDD-03 §14).

The pre-tool hook classifies a Bash command when it sees all of it; the tool log keeps only its
first 80 characters plus the verdict. Anything this module cannot prove read-only is not.
"""

from __future__ import annotations

import fnmatch
import re

# The one shell command a step skill runs, on top of its skill.yaml allowed_tools. SKILL.md
# declares it (SKL-V09) and tsl verify --inputs lists it in data.allowed_tools.
STEP_BASH = "Bash(tsl verify *)"

# The only tsl commands the forked step runner (truminds:step-runner, B1) may run: the step's
# own and its brief. The run-loop commands (next, review, decide, pr ...) stay with the main
# session, so a step in a subagent cannot move its own run on.
STEP_RUNNER_TSL = ("tsl verify *", "tsl step brief *")


def is_step_runner(agent_type: str) -> bool:
    """The call comes from the step runner subagent (hook input / tool log agent_type)."""
    return agent_type in ("step-runner", "truminds:step-runner") or agent_type.endswith(
        ":step-runner"
    )


# Variables that may prefix a command without changing which program runs or what it may touch.
SAFE_ENV = frozenset(
    {"PYTHONIOENCODING", "PYTHONUTF8", "NO_COLOR", "FORCE_COLOR", "LANG", "LC_ALL", "TERM"}
)
_ASSIGN = re.compile(r"""([A-Za-z_][A-Za-z0-9_]*)=("[^"]*"|'[^']*'|[^\s'"]*)\s+""")

# Programs that only read files or repository history, with flags that would make them write.
READ_ONLY = frozenset(
    {
        "cat",
        "head",
        "tail",
        "ls",
        "grep",
        "rg",
        "wc",
        "find",
        "sort",
        "uniq",
        "diff",
        "stat",
        "file",
        "pwd",
        "git",
    }
)
GIT_READ = frozenset({"log", "show", "diff", "status", "rev-parse", "ls-files", "blame"})
_WRITING_FLAGS = {
    "find": ("-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fls"),
    "sort": ("-o", "--output"),
    "git": ("--output",),
    "rg": ("--pre",),
    "file": ("-C", "--compile"),
}
# Chaining, redirection, substitution and backgrounding all make a command more than one read.
_UNSAFE = (">", "<", ";", "&", "`", "$(", "\n", "\r")
# Strict mode: refused anywhere, the cd folder and env values included (bash and PowerShell
# expand $ and ` inside double quotes too).
_STRICT_ANY = ("$", "`", "|", "<", ">", "\n", "\r")
_QUOTED = re.compile(r""""[^"]*"|'[^']*'""")
# PowerShell also reads typographic quotes as quotes (U+2018-U+201B single, U+201C-U+201E
# double), so `"x” (rm) “z"` is one ASCII-quoted string to _QUOTED but runs (rm) in
# PowerShell. They are refused outright rather than parsed.
_SMART_QUOTES = "\u2018\u2019\u201a\u201b\u201c\u201d\u201e\u201f"


def _ps_args_ok(cmd: str) -> bool:
    """None of PowerShell's argument-mode commands: no typographic quote, and no (...), {...}
    or @(...) outside ASCII quotes. Inside quotes both shells read ( ) @ { } as plain text."""
    if any(c in cmd for c in _SMART_QUOTES):
        return False
    bare = _QUOTED.sub("Q", cmd)  # the cd folder too: `cd a(rm)&&...` must not pass
    if any(c in bare for c in "\"'(){}"):  # an unbalanced quote or a bare bracket
        return False
    return re.search(r"(^|[\s,=])@", bare) is None


def strict_ok(cmd: str) -> bool:
    """No chaining, pipes, redirects, variables or substitution, and none of PowerShell's
    argument-mode commands (_ps_args_ok). Once $ and ` are refused, a quoted path such as
    "C:/P (x86)/c" or C:/Users/a@b/x.md still passes.

    Decide this on the whole command: the tool log keeps a cut target, and a cut inside a
    quote would look unbalanced, so the hook logs this verdict for H7 (strict_ok).
    """
    body = strip_cd(cmd)
    if any(c in cmd for c in _STRICT_ANY) or any(c in body for c in (";", "&")):
        return False
    return _ps_args_ok(cmd)


# `cd <dir> &&` or `cd <dir>;` in front of a command only picks the folder it runs in.
_CD = re.compile(r"""cd\s+("[^"]*"|'[^']*'|[^\s;&|'"]+)\s*(?:&&|;)\s*""")


def strip_cd(cmd: str) -> str:
    """The command without leading `cd <dir> &&` / `cd <dir>;` parts."""
    rest = cmd.strip()
    while m := _CD.match(rest):
        rest = rest[m.end() :]
    return rest


def strip_safe_env(cmd: str) -> str | None:
    """The command without leading SAFE_ENV assignments; None when another variable is set."""
    rest = cmd.strip()
    while m := _ASSIGN.match(rest):
        if m.group(1) not in SAFE_ENV:
            return None
        rest = rest[m.end() :]
    return rest


def _git_sub(args: list[str]) -> str | None:
    """git's subcommand after its global options; None for -c, which can run a pager or alias."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-c" or args[i].startswith("-c"):
            return None
        i += 2 if args[i] == "-C" else 1
    return args[i] if i < len(args) else None


def bash_allowed(
    cmd: str,
    allowed: list[str],
    agent_type: str = "",
    strict: bool = False,
    strict_verdict: bool | None = None,
) -> bool:
    """True when the command, after `cd` and safe env prefixes, matches a Bash(...) tool or tsl.

    Any tsl command is allowed in the main session; the step runner gets only STEP_RUNNER_TSL,
    as one command: fnmatch's * would also match `&& tsl decide ...` after it. strict (PowerShell,
    and the step runner) refuses chaining, pipes, redirects, substitution and variables first.
    strict_verdict is strict_ok() of the whole command, as the hook logged it: H7 only has the
    cut target, so it uses the logged verdict when there is one.
    """
    body = strip_cd(cmd)
    runner = is_step_runner(agent_type)
    if runner or strict:
        ok = strict_ok(cmd) if strict_verdict is None else strict_verdict
        if not ok:
            return False
    body = strip_safe_env(body) or body
    # The main session runs any tsl command (PowerShell too, so `tsl next --take-over` works
    # while a step is open); the step runner only its own.
    tsl = list(STEP_RUNNER_TSL) if runner else ["tsl *"]
    pats = [a[5:-1] for a in allowed if a.startswith("Bash(") and a.endswith(")")] + tsl
    return any(fnmatch.fnmatch(body, p) for p in pats)


def is_read_only(cmd: str, powershell: bool = False) -> bool:
    """True only for a pipeline of known read-only programs with no writing flags.

    PowerShell runs (...), {...} and @(...) arguments as commands, so `ls (Remove-Item src)`
    is not a read: those, and typographic quotes, make a PowerShell line not read-only.
    """
    if powershell and not _ps_args_ok(cmd):
        return False
    body = strip_safe_env(strip_cd(cmd))
    if not body or any(u in body for u in _UNSAFE) or "||" in body:
        return False
    for segment in body.split("|"):
        words = segment.split()
        if not words or words[0] not in READ_ONLY:
            return False
        if words[0] == "git" and _git_sub(words[1:]) not in GIT_READ:
            return False
        if any(w.startswith(f) for f in _WRITING_FLAGS.get(words[0], ()) for w in words[1:]):
            return False
    return True
