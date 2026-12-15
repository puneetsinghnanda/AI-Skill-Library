"""Pieces of the pull-request body built from run artifacts (pilot feedback: say what changed).

All text here is model-written or engineer-written, so it is treated as untrusted: one line,
truncated, markdown-escaped, and @mentions defanged (SEC-01 §6.2). Nothing is executed or fetched.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from tsl.approvals import questions_md
from tsl.core.frontmatter import FrontMatterError, split

# A default that asks for work is flagged "needs action before merge" when it contains one of
# these (case-insensitive). Deliberately simple: a false flag costs a look. Plain verbs such as
# "add" or "must" are left out: defaults use them to describe the design choice itself (HMS-7 Q-03
# "Add to GET /api/doctors/:id as a read-only field"), not extra work.
ACTION_RULE = re.compile(
    r"before merg(?:e|ing)|on this branch|should be added|\btodo\b|\bfollow[- ]up\b",
    re.IGNORECASE,
)
# The backslash is escaped too, so "\<" cannot turn an escape back into live markup.
_SPECIAL = re.compile(r"([\\`*_{}\[\]<>()#+!|~])")
MAX_BULLETS = 8
FINDING_CHARS = 200
TITLE_CHARS = 100  # PR title "<ticket>: <ticket title>" is cut with … beyond this


def ticket_title(comp_root: Path, ticket: str, run_id: str) -> str | None:
    """The ticket's title from the run's ticket.md front matter, on one line; None when missing."""
    p = comp_root / "artifacts" / ticket / run_id / "ticket.md"
    try:
        front = split(p.read_text(encoding="utf-8")).front
    except (OSError, UnicodeDecodeError, FrontMatterError):
        return None
    title = re.sub(r"\s+", " ", str(front.get("title") or "")).strip()
    return title or None


def pr_title(ticket: str, title: str | None, fallback: str) -> str:
    """'<ticket>: <ticket title>' so the PR list reads as the change; fallback without a title."""
    t = f"{ticket}: {title or fallback}"
    return t if len(t) <= TITLE_CHARS else t[: TITLE_CHARS - 1].rstrip() + "…"


def md(text: Any, limit: int = 200) -> str:
    """One line, truncated, markdown-escaped, @mentions defanged."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) > limit:
        s = s[: limit - 1].rstrip() + "…"
    s = _SPECIAL.sub(lambda m: "\\" + m.group(1), s.replace("&", "&amp;"))
    # zero-width space: no @mentions and no autolinked URLs
    return s.replace("@", "@​").replace("://", ":​//")


def _section(body: str, title: str) -> list[str]:
    out: list[str] = []
    on = False
    for line in body.split("\n"):
        if line.startswith("## "):
            on = line[3:].strip().lower() == title.lower()
            continue
        if on and line.startswith("- "):
            out.append(line[2:].strip())
    return out


def what_changed(comp_root: Path, impl_rel: str | None, design_rel: str | None) -> list[str]:
    """Bullets from the implement change record and the design; [] when neither is readable."""
    lines: list[str] = []
    front: dict[str, Any] = {}
    if impl_rel and (comp_root / impl_rel).is_file():
        try:
            doc = split((comp_root / impl_rel).read_text(encoding="utf-8"))
        except (FrontMatterError, OSError, UnicodeDecodeError):
            doc = None
        if doc is not None:
            front = dict(doc.front)
            if front.get("summary"):
                lines.append("- " + md(front["summary"], 400))
            files = _section(doc.body, "Changes")
            for f in files[:MAX_BULLETS]:
                path, sep, why = f.partition(" — ")
                lines.append(
                    f"- `{path.strip().replace('`', '')[:120]}`" + (f": {md(why)}" if sep else "")
                )
            if len(files) > MAX_BULLETS:
                lines.append(f"- … and {len(files) - MAX_BULLETS} more files in the change record")
            if not files:
                listed = [
                    x.get("files") or [] for x in front.get("code") or [] if isinstance(x, dict)
                ]
                flat = [str(p) for fl in listed for p in fl]
                lines += [f"- `{p.replace('`', '')[:120]}`" for p in flat[:MAX_BULLETS]]
    if design_rel and (comp_root / design_rel).is_file():
        try:
            dbody = split((comp_root / design_rel).read_text(encoding="utf-8")).body
        except (FrontMatterError, OSError, UnicodeDecodeError):
            dbody = ""
        eps = _endpoints(dbody)
        lines += [
            f"- API {md(e, 240)}" for e in eps[:MAX_BULLETS] if " — new" in e or " — changed" in e
        ]
    return lines


def _endpoints(dbody: str) -> list[str]:
    out: list[str] = []
    on = False
    for line in dbody.split("\n"):
        if line.startswith("## "):
            on = line[3:].strip().lower() == "components"
        elif on and line.strip() == "Endpoints:":
            out, on = [], True
            continue
        if on and line.startswith("- ") and re.match(r"^- (GET|POST|PUT|PATCH|DELETE) ", line):
            out.append(line[2:].strip())
        elif on and out and not line.strip():
            break
    return out


def pack_line(pack: dict[str, Any], repo: str | None, fresh_status: dict[str, Any] | None) -> str:
    """'built at abc1234, 3 commits behind' / 'up to date'; never 'fresh' when behind."""
    signed = pack.get("signed_at") or "never"
    if not fresh_status:
        return f"signed {signed} · distance from the code not checked"
    sb = fresh_status.get("state_block") or {}
    sha = (sb.get("source_sha") or {}).get(repo or "")
    behind = (sb.get("commits_behind") or {}).get(repo or "")
    at = f"built at {str(sha)[:7]}" if sha else "built"
    if behind is None:
        return f"signed {signed} · {at}, distance from the base not checked"
    state = "stale" if not sb.get("fresh") else ("up to date" if behind == 0 else "")
    if behind == 0:
        return f"signed {signed} · {at}, {state} (as of the last fetch)"
    tail = f"{behind} commit{'s' * (behind != 1)} behind" + (", stale" if state == "stale" else "")
    return f"signed {signed} · {at}, {tail} (as of the last fetch)"


def default_actions(text: str | None) -> bool:
    return bool(text and ACTION_RULE.search(text))


def unanswered(path: Path) -> list[dict[str, Any]]:
    """Non-blocking questions with no answer, latest revision of each."""
    if not path.is_file():
        return []
    try:
        qs = questions_md.parse(path.read_text(encoding="utf-8")).get("questions", [])
    except Exception:  # a broken file must not stop the PR
        return []
    return [
        q
        for q in questions_md.effective(qs).values()
        if not q.get("blocking") and not q.get("answer")
    ]


def question_lines(qs: list[dict[str, Any]]) -> list[str]:
    out = []
    for q in qs:
        d = q.get("proposed_default")
        flag = " ⚠ needs action before merge" if default_actions(d) else ""
        out.append(
            f"- {q['id']}: {md(q.get('question'), 200)} → default: "
            f"{md(d, 300) if d else 'no default'}{flag}"
        )
    return out


def finding_line(step: str, f: dict[str, Any]) -> str:
    text = md(f.get("text"), FINDING_CHARS)
    return f"- [{md(f.get('severity'), 20)}] {md(step, 20)}: {md(f.get('id'), 20)}" + (
        f" {text}" if text else ""
    )


# --- Tests: what the unit-test step covered and what the verifier ran (PR quality, Dec 2026) ---
# A reviewer sees in the PR itself which test covers which acceptance criterion, which ACs could
# not be unit-tested and why, and whether build, tests, lint and scans passed, without opening the
# companion repo. Built from the final unit-test attempt's artifact and its checks.json (which the
# signed record pins); anything unreadable gives one "not available" line, never a failed PR.
_AC = re.compile(r"\bS-(\d+)\s*/?\s*AC(\d+)\b|(?<![\w-])AC-(\d+)\b")
# Bare ACs after one with its story: "S-1 AC1, AC2", "S-1 AC1/AC3", "S-1 AC1 and AC4".
_AC_MORE = re.compile(r"\s*(?:[,/&]|\band\b)\s*(?:and\s+)?AC(\d+)\b")
_STEP_LABEL = {
    "build": "build",
    "test": "tests",
    "lint": "lint",
    "sast": "SAST",
    "secrets": "secrets",
    "coverage": "coverage",
}
_STATUS_MARK = {"pass": "✔", "fail": "✖", "skip": "skipped", "pending": "not run"}  # checks.v1
MAX_AC_ROWS = 30
# GitHub refuses a PR body over 65,536 characters; the Tests section keeps well under it.
MAX_SECTION_CHARS = 20_000
MAX_TESTS_PER_AC = 3
TEST_CHARS = 140


_INLINE = re.compile(r"^`?([\w./@-]+\.[A-Za-z]{1,5})`?\s*(?:\([^)]*\))?\s*:\s+(\S.*)$")
_PATHISH = re.compile(r"^`?([\w./@-]+\.[A-Za-z]{1,5})`?(?=[\s:(—-]|$)")


def _is_test_file(path: str) -> bool:
    """A path a unit-test line names as its file: has a folder, or a test-file name."""
    base = path.rsplit("/", 1)[-1]
    return "/" in path or bool(re.search(r"[._](?:test|spec)\.|^test_", base))


def _own_text(txt: str) -> str | None:
    """The test text after a path on the same bullet ("path — text", "path (new): text")."""
    dash = re.match(r"^`?[\w./@-]+`?\s+(?:—|-)\s+(.*)$", txt)
    if dash:
        return dash.group(1)
    inline = _INLINE.match(txt)
    return inline.group(2) if inline else None


def _bullets(body: str, title: str) -> list[tuple[str, str]]:
    """(file, text) for each test line of a section. Layouts the unit-test step has used: a
    `path` line followed by bullets; a path bullet with nested test bullets; one bullet per file
    ("- path — what it tests", "- path (new): what it tests"). A test bullet's wrapped lines,
    indented or not, and its own sub-bullets are part of it."""
    items: list[tuple[int, str]] = []  # (indent, text) per bullet; plain `path` lines as -1
    on = joinable = False
    for line in body.split("\n"):
        if line.startswith("#"):
            if line.startswith("## "):
                on = line[3:].strip().lower() == title.lower()
            joinable = False
            continue
        if not on:
            continue
        if not line.strip():
            joinable = False
            continue
        m = re.match(r"^(\s*)- (.*)$", line)
        if m:
            items.append((len(m.group(1)), m.group(2).strip()))
            joinable = True
        elif line.startswith("`"):
            items.append((-1, line.strip()))
            joinable = False
        elif joinable and items:  # a wrapped line of the bullet above, indented or not
            ind, txt = items[-1]
            items[-1] = (ind, txt + " " + line.strip())
        else:
            joinable = False  # a plain heading line such as "Tests in the API suite:"
    out: list[tuple[str, str]] = []
    cur_file, path_line = "", False
    i = 0
    while i < len(items):
        ind, txt = items[i]
        pm = _PATHISH.match(txt)
        kids: list[str] = []
        j = i + 1
        while j < len(items) and items[j][0] > max(ind, 0):
            kids.append(items[j][1])
            j += 1
        if ind == -1:  # a `path` line heading the bullets below it
            cur_file, path_line = (pm.group(1) if pm else txt.strip("`: ")), True
            i += 1
            continue
        if ind == 0 and kids and pm and _is_test_file(pm.group(1)):
            cur_file = pm.group(1)  # a path bullet: its sub-bullets are its tests
            own = _own_text(txt)  # "- path — text" or "- path (new): text", then sub-bullets
            # Kept when it names an AC or a REQ; a plain file note ("(Vitest, own database)") not.
            if own and (_ac_ids(own) or re.search(r"\bREQ-\d+", own)):
                out.append((cur_file, own))
            out += [(cur_file, k) for k in kids]
            i = j
            continue
        if ind == 0 and not path_line and pm and _is_test_file(pm.group(1)):
            rest = _own_text(txt)
            if rest is not None:  # "- path — text" or "- path (new): text"
                out.append((pm.group(1), rest))
                i += 1
                continue
        # A test bullet; sub-bullets under a test (not under a path) belong to it.
        out.append((cur_file, " ".join([txt, *kids]) if ind == 0 and kids else txt))
        i = j if ind == 0 and kids else i + 1
    return out


def _ac_ids(text: str) -> list[str]:
    """AC ids a line names, in order: `S-1 AC2` (stories) or `AC-3` (change plan)."""
    ids: list[str] = []

    def add(aid: str) -> None:
        if aid not in ids:
            ids.append(aid)

    for m in _AC.finditer(text):
        if not m.group(1):
            add(f"AC-{int(m.group(3))}")
            continue
        story = int(m.group(1))
        add(f"S-{story} AC{int(m.group(2))}")
        pos = m.end()
        while more := _AC_MORE.match(text, pos):
            add(f"S-{story} AC{int(more.group(1))}")
            pos = more.end()
    return ids


def _ac_key(aid: str) -> tuple[int, int]:
    nums = [int(n) for n in re.findall(r"\d+", aid)]
    return (nums[0], nums[1]) if len(nums) > 1 else (0, nums[0])


def _short(text: str) -> str:
    """A test line without its ids ("HMS-31 REQ-1/REQ-2:", "Covers S-1 AC1.") for the AC table."""
    t = re.sub(
        r"\s*\bCovers?\s+(?:S-\d+\s*/?\s*AC\d+|AC-\d+)(?:[^.]|\.(?!\s|$))*\.?\s*$",
        "",
        text,
        flags=re.IGNORECASE,
    )
    t = re.sub(r"^(?:[A-Z]+-\d+\s+)?(?:REQ-\d+[/,\s]*)+(?:\w+\s*)?:\s*", "", t)
    return t.strip() or text


def _file_label(path: str) -> str:
    p = path.replace("\\", "/")
    if not _PATHISH.match(p):  # no file above the test, or a topic heading
        return "Test"
    if "/web/" in f"/{p}" or "__tests__" in p:
        return "Web"
    if "/api/" in f"/{p}":
        return "API"
    return p.rsplit("/", 1)[-1]


def _verifier_line(checks: dict[str, Any]) -> str:
    import hashlib

    ver = checks.get("verifier")
    h3: dict[str, Any] = next(
        (g for g in checks.get("gates") or [] if isinstance(g, dict) and g.get("id") == "H3"), {}
    )
    if not isinstance(ver, dict) or not ver.get("steps"):
        st = str(h3.get("status") or "not run")
        return f"- **Verifier:** {_STATUS_MARK.get(st, md(st, 20))} (no step results recorded)"
    profile = str(ver.get("profile") or "")
    local = (
        ver.get("image_digest")
        == "sha256:" + hashlib.sha256(f"local:{profile}".encode()).hexdigest()
    )
    # The profile comes from tsl's own checks.json, not the model: shown as code, no escaping.
    shown = re.sub(r"[^A-Za-z0-9@._-]", "", profile)[:40]
    where = f"`{shown}`, {'on the engineer’s machine' if local else 'in Docker'}"
    parts = []
    for s in ver["steps"]:
        name = str(s.get("name") or "")
        if name not in _STEP_LABEL:
            continue
        mark = _STATUS_MARK.get(str(s.get("status")), md(s.get("status"), 20))
        secs = s.get("duration_ms")
        took = f" ({round(int(secs) / 1000)} s)" if name == "test" and isinstance(secs, int) else ""
        parts.append(f"{_STEP_LABEL[name]} {mark}{took}")
    failed = [s for s in ver["steps"] if s.get("name") in _STEP_LABEL and s.get("status") == "fail"]
    lead = "✖ **Verifier failed**" if failed else "**Verifier**"
    return f"- {lead} ({where}): " + " · ".join(parts)


def test_results(
    comp_root: Path,
    ut_rel: str | None,
    checks_sha256: str | None = None,
    repo: str | None = None,
) -> list[str]:
    """The PR body's Tests section from the final unit-test attempt; [] when the run has none.
    `checks_sha256` is the signed record's: verifier results are shown only from a checks.json
    that still matches it. `repo` is the PR's product repo: files are that repo's, and the
    verifier line is shown only when the result is that repo's."""
    if not ut_rel:
        return []
    try:
        return _cap(_test_results(comp_root, ut_rel, checks_sha256, repo), ut_rel)
    except Exception as exc:  # the PR must open even when these files are unreadable
        return [f"- Test results not available ({type(exc).__name__}); see {ut_rel}"]


def _size(lines: list[str]) -> int:
    return sum(len(x) + 1 for x in lines)


def _cap(lines: list[str], ut_rel: str) -> list[str]:
    """Keep the section under MAX_SECTION_CHARS: drop the collapsed test list first, then table
    rows from the end, each time saying where the full list is."""
    if _size(lines) <= MAX_SECTION_CHARS:
        return lines
    if "</details>" in lines:
        start = next(i for i, x in enumerate(lines) if x.startswith("<details>"))
        end = lines.index("</details>")
        total = re.search(r"All (\d+) test lines", lines[start])
        n = total.group(1) if total else "the"
        lines = [*lines[:start], f"- All {n} test lines: see {ut_rel}", *lines[end + 1 :]]
    heads = ("| AC | Covered by |", "| Requirement | Covered by |")
    rows = [
        i
        for i, x in enumerate(lines)
        if x.startswith("| ") and x not in heads and not x.startswith("| … |")
    ]
    dropped = 0
    while rows and _size(lines) > MAX_SECTION_CHARS - 200:
        lines.pop(rows.pop())
        dropped += 1
    if dropped:
        for x in lines:  # rows the table had already left out ("| … | and 150 more ACs …")
            if earlier := re.match(r"^\| … \| and (\d+) more", x):
                dropped += int(earlier.group(1))
        lines = [x for x in lines if not x.startswith("| … |")]
        at = max(i for i, x in enumerate(lines) if x.startswith("| "))
        lines.insert(at + 1, f"| … | and {dropped} more rows in {ut_rel} |")
    return lines


def _test_results(
    comp_root: Path, ut_rel: str, checks_sha256: str | None, repo: str | None
) -> list[str]:
    import json

    from tsl.core.hashing import sha256_file
    from tsl.core.paths import sibling

    art = comp_root / ut_rel
    if not art.is_file():
        return [f"- Test results not available: {ut_rel} is missing"]
    body = split(art.read_text(encoding="utf-8")).body
    lines: list[str] = []
    cp = comp_root / sibling(ut_rel, ".checks.json")
    checks_rel = sibling(ut_rel, ".checks.json")
    checks = json.loads(cp.read_text(encoding="utf-8")) if cp.is_file() else {}
    if checks_sha256 and (not cp.is_file() or sha256_file(cp) != checks_sha256):
        lines.append(
            "- ✖ **Verifier results do not match the signed record** "
            f"({checks_rel} changed or was removed after the step was decided)"
        )
        checks = {}
    changes = [pc for pc in checks.get("product_changes") or [] if isinstance(pc, dict)]
    repos = {str(pc.get("repo")) for pc in changes if pc.get("repo")}
    if checks:
        if repo and repos and repo not in repos:
            lines.append("- **Verifier:** the unit-test step changed nothing in this repo")
        elif repo and len(repos) > 1:
            # checks.json keeps one verifier result, the last repo's: not shown as this repo's.
            h3: dict[str, Any] = next(
                (
                    g
                    for g in checks.get("gates") or []
                    if isinstance(g, dict) and g.get("id") == "H3"
                ),
                {},
            )
            mark = _STATUS_MARK.get(str(h3.get("status")), "not run")
            lines.append(
                f"- **Verifier:** {mark} over the run's {len(repos)} repos (H3); results per repo "
                f"are not kept, see {checks_rel}"
            )
        else:
            lines.append(_verifier_line(checks))
    elif not checks_sha256:
        lines.append("- **Verifier:** no result recorded")
    files = [
        str(f)
        for pc in changes
        if not repo or not pc.get("repo") or pc.get("repo") == repo
        for f in pc.get("files") or []
    ]
    if files:
        shown = ", ".join(f"`{f.replace('`', '')[:120]}`" for f in files[:MAX_BULLETS])
        more = f" and {len(files) - MAX_BULLETS} more" if len(files) > MAX_BULLETS else ""
        lines.append(f"- **Files changed by the unit-test step:** {shown}{more}")

    tests = _bullets(body, "Tests")
    unknown = _bullets(body, "Unknown")
    covered: dict[str, list[str]] = {}
    for fpath, text in tests:
        for aid in _ac_ids(text):
            covered.setdefault(aid, []).append(f"{_file_label(fpath)}: {_short(text)}")
    untested: dict[str, str] = {}
    for _f, text in unknown:
        for aid in _ac_ids(text):
            if aid not in covered:
                untested.setdefault(
                    aid, re.sub(r"^\s*(?:S-\d+\s*/?\s*AC\d+|AC-\d+)[\s:,—-]*", "", text)
                )
    if covered or untested:
        n_cov, n_un = len(covered), len(untested)
        whole = " (whole run, all repos)" if len(repos) > 1 else ""
        lines.append(
            f"- **Acceptance criteria{whole}:** {n_cov} covered by a test"
            + (f", ⚠ {n_un} not unit-tested (reason below)" if n_un else "")
        )
        lines += ["", "| AC | Covered by |", "|---|---|"]
        rows = sorted(set(covered) | set(untested), key=_ac_key)
        for aid in rows[:MAX_AC_ROWS]:
            if aid in covered:
                ts = covered[aid]
                cell = " · ".join(md(t, TEST_CHARS) for t in ts[:MAX_TESTS_PER_AC])
                if len(ts) > MAX_TESTS_PER_AC:
                    cell += f" · and {len(ts) - MAX_TESTS_PER_AC} more"
            else:
                cell = "⚠ not unit-tested: " + md(untested[aid], TEST_CHARS)
            lines.append(f"| {aid} | {cell} |")
        if len(rows) > MAX_AC_ROWS:
            lines.append(f"| … | and {len(rows) - MAX_AC_ROWS} more ACs in {ut_rel} |")
    elif tests:
        # Older unit-test artifacts name requirements only (REQ-n): show those instead.
        reqs: dict[str, list[str]] = {}
        for fpath, text in tests:
            for rid in dict.fromkeys(f"REQ-{int(n)}" for n in re.findall(r"\bREQ-(\d+)", text)):
                reqs.setdefault(rid, []).append(f"{_file_label(fpath)}: {_short(text)}")
        if reqs:
            lines.append(
                f"- **Requirements:** {len(reqs)} named by a test (no AC ids on the test lines)"
            )
            lines += ["", "| Requirement | Covered by |", "|---|---|"]
            order = sorted(reqs, key=lambda r: int(r.split("-")[1]))
            for rid in order[:MAX_AC_ROWS]:
                ts = reqs[rid]
                cell = " · ".join(md(t, TEST_CHARS) for t in ts[:MAX_TESTS_PER_AC])
                if len(ts) > MAX_TESTS_PER_AC:
                    cell += f" · and {len(ts) - MAX_TESTS_PER_AC} more"
                lines.append(f"| {rid} | {cell} |")
            if len(order) > MAX_AC_ROWS:
                lines.append(f"| … | and {len(order) - MAX_AC_ROWS} more in {ut_rel} |")
        else:
            lines.append("- **Acceptance criteria:** no AC or REQ ids named on the test lines")
    if tests:
        lines += ["", f"<details><summary>All {len(tests)} test lines</summary>", ""]
        lines += [f"- {md(_file_label(f), 60)}: {md(t, 300)}" for f, t in tests[:60]]
        if len(tests) > 60:
            lines.append(f"- … and {len(tests) - 60} more in {ut_rel}")
        lines += ["", "</details>"]
    return lines
