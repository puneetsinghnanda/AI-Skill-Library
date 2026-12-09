"""Hard gates H1-H7 and generic soft checks (SDD-03 §4, §5.1). Plain code, deterministic."""

from __future__ import annotations

import contextlib
import fnmatch
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tsl.core.clock import parse_iso
from tsl.core.errors import TslError
from tsl.core.frontmatter import headings, norm_title, section_text
from tsl.core.hashing import sha256_bytes, sha256_file
from tsl.harness import citations, detectors, injection
from tsl.harness.artifact import Artifact
from tsl.harness.skillchecks import CheckEnv, CheckOutcome, run_declared
from tsl.orchestrator.skills import Skill

ABORT_CODES = {"E-SEC-01", "E-SEC-02", "E-POL-01", "E-POL-02", "E-POL-03", "E-POL-04", "E-POL-05"}
GATE_ORDER = ("H7", "H6", "H1", "H2", "H5", "H4", "H3")
SKILL_CODE = {"H1": "E-H1-04", "H2": "E-H2-02", "H4": "E-H4-04", "H5": "E-H5-02"}
AC_VALUE = re.compile(
    r"\b\d+(?:\.\d+)?\s?(?:ms|milliseconds?|s|sec|seconds?|minutes?|mins?|hours?|"
    r"days?|weeks?|%|percent|mb|gb|kb|items?|per page|requests?)\b",
    re.I,
)


@dataclass
class GateResult:
    id: str
    status: str = "pass"
    codes: list[str] = field(default_factory=list)
    details: list[str] = field(default_factory=list)
    check_ids: list[str] = field(default_factory=list)

    def fail(self, code: str, detail: str, check_id: str | None = None) -> None:
        self.status = "fail"
        if code not in self.codes:
            self.codes.append(code)
        self.details.append(detail)
        if check_id and check_id not in self.check_ids:
            self.check_ids.append(check_id)

    def record(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "id": self.id,
            "pass": self.status in ("pass", "skip"),
            "status": self.status,
            "codes": self.codes,
            "detail": "; ".join(self.details)[:1000],
        }
        if self.check_ids:
            d["check_ids"] = self.check_ids
        return d


@dataclass
class CheckInput:
    root: Path
    art: Artifact
    skill: Skill | None
    repos: set[str]
    clones: dict[str, Path]
    state: dict[str, Any] | None = None
    attempt: dict[str, Any] | None = None
    expected_inputs: list[dict[str, Any]] = field(default_factory=list)
    tool_log: Path | None = None
    tool_log_prior: list[str] = field(default_factory=list)
    policy: dict[str, Any] | None = None
    product_scopes: dict[str, str] = field(default_factory=dict)
    read_only: set[str] = field(default_factory=set)
    product_changes: list[dict[str, Any]] | None = None
    h4_allow: frozenset[str] = frozenset()
    key_lookup: Any = None  # callable key_id -> facts dict | None
    link_hosts: tuple[str, ...] = ()
    standalone: bool = False
    # Reads product files at the pinned SHA, as the citation check does (H4 product cites).
    resolver: Any = None
    # SC-INJ-01 marker list (SEC-01 §6.5); None means no marker file, so the check is skipped
    injection_markers: injection.Markers | None = None


@dataclass
class CheckRun:
    gates: dict[str, GateResult]
    soft: list[dict[str, Any]]
    inputs: list[dict[str, Any]]
    tool_log_sha256: str
    skill_checks: list[CheckOutcome]
    injection_hits: list[injection.InjectionHit] = field(default_factory=list)


def iter_cites(front: dict[str, Any]) -> list[tuple[str, Any]]:
    """(where, cite) for every citation in the structured front matter."""
    out: list[tuple[str, Any]] = []
    for i, c in enumerate(front.get("claims", []) or []):
        for j, x in enumerate(c.get("cites", []) or []):
            out.append((f"claims/{i}/cites/{j}", x))
    for i, q in enumerate(front.get("questions", []) or []):
        for j, x in enumerate(q.get("evidence", []) or []):
            out.append((f"questions/{i}/evidence/{j}", x))
    for i, r in enumerate(front.get("requirements", []) or []):
        for j, x in enumerate(r.get("cites", []) or []):
            out.append((f"requirements/{i}/cites/{j}", x))
    return out


def ref_of(c: Any) -> str:
    return str(c["ref"]) if isinstance(c, dict) else str(c)


# ------------------------------------------------------------------------------------ H1
def h1(ci: CheckInput) -> GateResult:
    from tsl.schemas.registry import errors, index, readable

    g = GateResult("H1")
    art = ci.art
    if art.doc is None:
        g.fail("E-H1-01", f"front matter missing or not valid YAML in {art.rel}", "GEN-STRUCT-01")
        return g
    sid = art.schema
    try:
        target = readable(sid, art.rel)
    except TslError:
        g.fail("E-SCH-01", f"schema {sid} not readable by this tsl", "GEN-SCHEMA-01")
        return g
    if not target or target not in index():
        g.fail("E-H1-02", f"unknown schema {sid or '(none)'}", "GEN-SCHEMA-01")
        return g
    for e in errors("envelope.v1", art.front):
        g.fail("E-H1-04", f"envelope {e.pointer or '/'}: {e.message}", "GEN-SCHEMA-01")
    for e in errors(target, art.front):
        g.fail("E-H1-04", f"body {e.pointer or '/'}: {e.message}", "GEN-SCHEMA-01")
    from tsl.schemas.registry import body_hints

    if body_hints(target).get("x-claims-required") and not art.front.get("claims"):
        g.fail("E-H1-04", "claims required by the body schema", "GEN-SCHEMA-01")
    if ci.skill is not None:
        want = ci.skill.artifact_output.get("schema")
        if want and sid != want:
            g.fail(
                "E-H1-03", f"envelope schema {sid} does not match run state {want}", "GEN-SCHEMA-01"
            )
    if ci.state is not None and ci.attempt is not None:
        expect = {
            "run_id": ci.state["run_id"],
            "step": art.step,
            "attempt": ci.attempt["n"],
            "skill": ci.attempt["skill"],
        }
        for k, v in expect.items():
            if art.front.get(k) != v:
                g.fail(
                    "E-H1-03", f"envelope {k} {art.front.get(k)} != state {k} {v}", "GEN-SCHEMA-01"
                )
        given = {i["path"] for i in ci.expected_inputs if i.get("sha256")}
        env_in = {i.get("path") for i in art.front.get("inputs", []) or [] if isinstance(i, dict)}
        if env_in != given:
            g.fail(
                "E-H1-03", "envelope inputs differ from the inputs tsl next gave", "GEN-SCHEMA-01"
            )
    for where, c in iter_cites(art.front):
        if citations.parse(ref_of(c), ci.repos) is None:
            g.fail(
                "E-H1-05",
                f"citation {ref_of(c)[:120]} at /{where} does not match the format "
                f"({citations.format_error(ref_of(c), ci.repos).split(': ', 1)[-1]})",
                "GEN-CITE-01",
            )
    from tsl.orchestrator.skills import reads_run_states

    states = ci.skill is not None and reads_run_states(ci.skill.meta)
    for ref in other_run_refs(
        art.text, str(art.front.get("run_id") or ""), ci.expected_inputs, run_states=states
    ):
        g.fail(
            "E-H1-06",
            f"the artifact refers to another run's file {ref[:160]}; use only this run's files "
            "and the inputs tsl gave",
            "GEN-CITE-01",
        )
    return g


# A run's own folders: artifacts/<ticket>/<run_id>/... and runs/<run_id>/... A path ends at
# whitespace, an anchor, quotes, brackets, a comma or semicolon, Markdown emphasis or a table pipe
# (`**runs/<run>/state.json**`, `| runs/<run>/a.md |`).
OTHER_RUN = re.compile(
    r"(?<![\w.-])((?:artifacts/[A-Za-z0-9._-]+/|runs/)(run_[A-Za-z0-9]+)"
    r"(?:/[^\s#'\"`()\[\],;|*<>{}]*)?)"
)

# The portal's run page, https://<host>/runs/<run_id>, with page segments (/steps/req), a query or
# a fragment, but no file name: a web page about a run, not one of its files (H-25). Any other link
# that names a run path (GitHub, raw file hosts, a file server, file://) is still checked.
RUN_PAGE = re.compile(
    r"https?://[^/\s<>()\[\]{}\"'`|*]+/runs/run_[0-9A-HJKMNP-TV-Z]{26}"
    # The whole path must match: a file name after it (`/ide-answers.md`) makes it a file link.
    r"(?:/[A-Za-z0-9_-]+)*/?(?![\w./-])(?:\?[^\s#<>()\[\]{}\"'`|*,;]*)?(?:#[A-Za-z0-9_-]*)?",
    re.IGNORECASE,
)


def other_run_refs(
    text: str, run_id: str, inputs: list[dict[str, Any]], *, run_states: bool = False
) -> list[str]:
    """Paths into another run's folders that the artifact names (cites or prose). Runs are
    independent: a run never builds on, or cites, another run's artifacts, answers or questions,
    even of the same ticket. A declared input is allowed, and with `run_states` (a skill with a
    run-state.v1 input, status-report) so is runs/<run>/state.json. A link to the portal's run
    page is not a file (RUN_PAGE); scanning resumes where the link ends, so a path written right
    after it is still found."""
    if not run_id:
        return []
    given = {str(i.get("path")) for i in inputs}
    out: list[str] = []
    flat = text.replace("\\", "/")
    pages = [m.span() for m in RUN_PAGE.finditer(flat)]
    pos = 0
    while (m := OTHER_RUN.search(flat, pos)) is not None:
        page_end = next((e for s, e in pages if s <= m.start() < e), None)
        if page_end is not None:
            pos = max(page_end, m.start() + 1)
            continue
        pos = m.end()
        path, rid = m.group(1).rstrip(".,;:"), m.group(2)
        if rid == run_id:
            continue
        if run_states and path.split("/")[0] == "runs" and path.split("/")[2:] == ["state.json"]:
            continue
        if path not in given and path not in out:
            out.append(path)
    return out


# ------------------------------------------------------------------------------------ H2
def _unknown_items(front: dict[str, Any]) -> list[tuple[str, bool | None]]:
    qs = {q.get("id"): q for q in front.get("questions", []) or []}
    links = {u.get("id"): u.get("question") for u in front.get("unknowns", []) or []}
    out: list[tuple[str, bool | None]] = []
    for u in front.get("unknown", []) or []:
        if isinstance(u, dict):
            out.append((str(u.get("id")), bool(u.get("blocking"))))
        else:
            q = qs.get(links.get(u))
            out.append((str(u), None if q is None else bool(q.get("blocking"))))
    return out


def h2(ci: CheckInput, skill_checks: list[CheckOutcome]) -> GateResult:
    from tsl.schemas.registry import body_hints, index

    g = GateResult("H2")
    art = ci.art
    if art.doc is None:
        g.status = "skip"
        return g
    body = art.doc.body
    hs = headings(body)
    sid = art.schema
    req = body_hints(sid).get("x-required-sections", []) if sid in index() else []
    for r in req:
        match = [
            h for h in hs if norm_title(h.title) == norm_title(r["title"]) and h.level == r["level"]
        ]
        if not match:
            g.fail(
                "E-H2-01",
                f"section '{r['title']}' (level {r['level']}) missing in {Path(art.rel).name}",
                "GEN-SECT-01",
            )
            continue
        text = section_text(body, match[0], hs)
        if len(re.sub(r"\s", "", text)) < int(r.get("min_chars", 1)):
            g.fail("E-H2-02", f"section '{r['title']}' is empty", "GEN-SECT-01")
    f = art.front
    lists_ok = all(isinstance(f.get(k), list) for k in ("known", "assumed", "unknown"))
    if not lists_ok or not f.get("known"):
        g.fail(
            "E-H2-03",
            "known, assumed and unknown lists required; known must not be empty",
            "GEN-SECT-01",
        )
    elif any(b is None for _, b in _unknown_items(f)):
        g.fail("E-H2-03", "every unknown item must be marked blocking or not", "GEN-SECT-01")
    _skill_into(g, "H2", skill_checks)
    return g


def _skill_into(g: GateResult, gate: str, outcomes: list[CheckOutcome]) -> None:
    for o in outcomes:
        if o.gate == gate and o.status == "fail":
            g.fail(SKILL_CODE.get(gate, "E-CHK-01"), f"{o.id}: {o.detail}", o.id)


# ------------------------------------------------------------------------------------ H4
def h4(ci: CheckInput) -> tuple[GateResult, list[detectors.Hit]]:
    g = GateResult("H4")
    hits = detectors.scan(ci.art.text, ci.h4_allow, cite_repos=frozenset(ci.repos))
    for h in hits:
        if h.kind == "secret":
            g.fail("E-SEC-01", f"rule {h.rule_id} line {h.line}", "GEN-SECRET-01")
        elif h.kind == "pii":
            g.fail("E-SEC-02", f"rule {h.rule_id} line {h.line}", "GEN-PII-01")
    if ci.art.doc is not None:
        from tsl.schemas.registry import body_hints, index

        sid = ci.art.schema
        fields = body_hints(sid).get("x-acceptance-criteria", []) if sid in index() else []
        if fields:
            _invented_values(ci, g, fields)
    return g, hits


def _product_lines(ci: CheckInput, cites: list[Any]) -> str:
    """The product code lines the cites name as <repo>:<path>#L<n>[-L<m>], lower case.

    A value quoted from the cited line (change-plan rule 11: an unchanged behaviour stated from
    product code) is not invented. The lines are read as the citation check reads them: at the
    pinned SHA through ci.resolver, never the working tree, so the result does not depend on
    the branch checked out. Without a resolver (eval, CI) no product line counts.
    """
    from tsl.harness import citations

    if ci.resolver is None:
        return ""
    out = ""
    for c in cites:
        ref = c.get("ref") if isinstance(c, dict) else c  # a cite may be {ref, quote}
        cite = citations.parse(str(ref or ""), ci.repos)
        m = citations.LINES.match(cite.anchor) if cite and cite.repo else None
        if cite is None or m is None:
            continue
        text, _err = ci.resolver.read(cite)
        if text is None:
            continue
        a = int(m.group(1))
        b = int(m.group(2) or a)
        out += "\n".join(text.split("\n")[a - 1 : b]).lower() + "\n"
    return out


def _served_cites(ci: CheckInput, item: dict[str, Any]) -> list[Any]:
    """The item's own cites and those of the requirements it traces to (reqs): rule 11 lets
    the product-code cite sit on the criterion or on the REQ it serves."""
    reqs = {str(r) for r in item.get("reqs") or []}
    out = list(item.get("cites") or [])
    for r in ci.art.front.get("requirements", []) or []:
        if isinstance(r, dict) and str(r.get("id")) in reqs:
            out += list(r.get("cites") or [])
    return out


def _invented_values(ci: CheckInput, g: GateResult, fields: list[str]) -> None:
    from tsl.harness.jsonpath import select

    corpus = ""
    for i in ci.expected_inputs:
        p = ci.root / str(i.get("path", ""))
        if i.get("path") and p.is_file():
            corpus += p.read_text(encoding="utf-8", errors="replace").lower() + "\n"
    assumed = set(ci.art.front.get("assumed", []) or [])
    norm = re.sub(r"\s+", "", corpus)
    for fpath in fields:
        parent = fpath.rsplit(".", 1)[0]
        leaf = fpath.rsplit(".", 1)[1]
        for item in select(ci.art.front, parent):
            if not isinstance(item, dict):
                continue
            text = str(item.get(leaf, ""))
            linked = {str(x) for x in (item.get("assumptions") or [])} & assumed
            own = norm + re.sub(r"\s+", "", _product_lines(ci, _served_cites(ci, item)))
            for v in AC_VALUE.findall(text):
                if re.sub(r"\s+", "", v.lower()) not in own and not linked:
                    g.fail(
                        "E-H4-04",
                        f"value '{v}' in {item.get('id', fpath)} not found in inputs "
                        "and not linked to an assumption",
                        "GEN-AC-01",
                    )


# ------------------------------------------------------------------------------------ H5
def _foundation(ci: CheckInput) -> set[str]:
    ids: set[str] = {str(r["id"]) for r in ci.art.front.get("requirements", []) or []}
    # A defect ticket has no REQ ids; triage and the code steps after it trace the ticket itself.
    if ci.state and ci.state.get("ticket"):
        ids.add(str(ci.state["ticket"]))
    base = ci.root / "context" / "intent-baseline.md"
    if base.is_file():
        ids |= set(re.findall(r"\b[A-Z]+-[0-9]+\b", base.read_text(encoding="utf-8")))
    for i in ci.expected_inputs:
        p = ci.root / str(i.get("path", ""))
        if not i.get("schema") or not p.is_file():
            continue
        from tsl.core.frontmatter import FrontMatterError, split

        with contextlib.suppress(FrontMatterError, KeyError, TypeError):
            front = split(p.read_text(encoding="utf-8")).front
            if i.get("schema") == "intent.v1":
                ids |= {str(r["id"]) for r in front.get("requirements", [])}
            else:
                # Downstream steps (threat, impl, ut, ...) do not read the intent; the REQ ids
                # an upstream artifact traced, and that its own H5 accepted, are the foundation.
                ids |= {str(t) for t in front.get("trace", []) or []}
    return ids


def _code_matches(ci: CheckInput, g: GateResult) -> None:
    """A code skill's code[] must be the branch diff tsl measured, copied from verify --inputs."""
    if ci.skill is None or not ci.skill.is_code or not ci.product_changes:
        return
    declared = {
        str(c.get("repo")): c for c in ci.art.front.get("code", []) or [] if isinstance(c, dict)
    }
    for ch in ci.product_changes:
        c = declared.get(str(ch["repo"]))
        if c is None:
            g.fail("E-H5-03", f"code[] has no entry for {ch['repo']}", "GEN-CODE-01")
        elif c.get("diff_sha256") != ch["diff_sha256"] or sorted(c.get("files") or []) != sorted(
            ch["files"]
        ):
            g.fail(
                "E-H5-03",
                f"code[] for {ch['repo']} does not match the branch diff; re-run "
                "tsl verify --inputs after the last edit and copy code[] from data.envelope",
                "GEN-CODE-01",
            )


def upstream_scans(root: Path, inputs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """SAST and secrets reports from the H3 record of each change.v1 input."""
    from tsl.core.jsonio import read_json
    from tsl.core.paths import sibling

    out: list[dict[str, Any]] = []
    for i in inputs:
        if i.get("schema") != "change.v1":
            continue
        p = root / sibling(str(i["path"]), ".checks.json")
        if not p.is_file():
            continue
        for s in (read_json(p).get("verifier") or {}).get("steps", []):
            if s.get("name") in ("sast", "secrets") and s.get("report_sha256"):
                out.append({"kind": s["name"], "report_sha256": s["report_sha256"]})
    return out


def _scans_match(ci: CheckInput, g: GateResult) -> None:
    """A secure review attaches every H3 scan, unchanged (E-SEC-03)."""
    if ci.art.schema != "secure-review.v1":
        return
    want = upstream_scans(ci.root, ci.expected_inputs)
    have = {
        (str(s.get("kind")), str(s.get("report_sha256")))
        for s in ci.art.front.get("scans", []) or []
        if isinstance(s, dict)
    }
    for s in want:
        if (s["kind"], s["report_sha256"]) not in have:
            g.fail(
                "E-SEC-03",
                f"{s['kind']} scan {str(s['report_sha256'])[:12]} is not in scans[] unchanged",
                "GEN-SCAN-01",
            )


def h5(ci: CheckInput, skill_checks: list[CheckOutcome]) -> GateResult:
    from tsl.harness.jsonpath import select
    from tsl.schemas.registry import body_hints, index

    g = GateResult("H5")
    if ci.art.doc is None:
        g.status = "skip"
        return g
    front = ci.art.front
    trace = list(front.get("trace", []) or [])
    if ci.skill is not None and ci.skill.trace_required and not trace:
        g.fail("E-H5-01", "trace is empty", "GEN-TRACE-01")
    found = _foundation(ci)
    sid = ci.art.schema
    xtrace = body_hints(sid).get("x-trace", []) if sid in index() else []
    traced: list[str] = list(trace)
    for fp in xtrace:
        for v in select(front, fp):
            traced.extend(v if isinstance(v, list) else [v])
    for t in dict.fromkeys(traced):
        if str(t) not in found:
            g.fail("E-H5-02", f"trace id {t} not found", "GEN-TRACE-01")
    if ci.skill is not None and ci.skill.harness.get("trace_coverage") == "full":
        req_ids = {i for i in found if i.startswith("REQ-")}
        for r in sorted(req_ids - {str(x) for x in traced}):
            g.fail("E-H5-01", f"{r} is not traced by any item", "GEN-TRACE-01")
    for ch in ci.product_changes or []:
        scope = ci.product_scopes.get(str(ch["repo"]))
        for f in ch.get("files", []):
            if scope is None or not (scope in (".", "") or f.startswith(scope.rstrip("/") + "/")):
                g.fail("E-POL-01", f"{ch['repo']}:{f} outside allowed scope", "GEN-SCOPE-01")
            elif ci.policy and any(
                fnmatch.fnmatch(f, d.split("/", 1)[-1]) or fnmatch.fnmatch(f, d)
                for d in ci.policy.get("deny", [])
                if d.startswith("**")
            ):
                g.fail("E-POL-01", f"{ch['repo']}:{f} matches a write deny rule", "GEN-SCOPE-01")
    _code_matches(ci, g)
    _scans_match(ci, g)
    if ci.policy and ci.tool_log and ci.tool_log.is_file() and ci.attempt is not None:
        for e in _log_entries(ci.tool_log):
            if not _in_attempt(e, ci):
                continue
            is_write = e.get("tool") in ("Write", "Edit", "NotebookEdit")
            if (
                is_write
                and e.get("decision") == "allow"
                and not path_allowed(str(e.get("target", "")), ci.policy)
            ):
                g.fail(
                    "E-POL-01",
                    f"logged write outside scope: {str(e.get('target'))[:80]}",
                    "GEN-SCOPE-01",
                )
    _skill_into(g, "H5", skill_checks)
    return g


def path_allowed(target: str, policy: dict[str, Any]) -> bool:
    t = target.replace("\\", "/")
    if any(fnmatch.fnmatch(t, d) for d in policy.get("deny", [])):
        return False
    return any(fnmatch.fnmatch(t, a) for a in policy.get("allow", []))


# ------------------------------------------------------------------------------------ H6
def h6(ci: CheckInput) -> tuple[GateResult, list[dict[str, Any]]]:
    g = GateResult("H6")
    inputs: list[dict[str, Any]] = []
    if ci.standalone:
        g.status = "skip"
        return g, inputs
    declared = {
        (i.get("path"), i.get("sha256"))
        for i in ci.art.front.get("inputs", []) or []
        if isinstance(i, dict)
    }
    memo: dict[str, bool] = {}
    for i in ci.expected_inputs:
        rel = str(i.get("path") or "")
        p = ci.root / rel
        if not rel or not p.is_file():
            if i.get("required", True):
                g.fail("E-IN-01", f"required input {i['name']} missing", "GEN-INPUT-01")
            continue
        cur = sha256_file(p)
        rec_sha = next((s for (pp, s) in declared if pp == rel), None)
        if rec_sha is not None and rec_sha != cur:
            g.fail(
                "E-IN-02",
                f"input {rel} changed after use; re-run step '{i.get('step') or '?'}'",
                "GEN-INPUT-01",
            )
            continue
        if i.get("step"):
            vrel = rel[:-3] + ".verification.json" if rel.endswith(".md") else ""
            ok, why, vsha = _record_ok(ci, vrel, cur, memo)
            if not ok:
                g.fail(
                    "E-H6-03",
                    f"upstream record for {i['name']} {why}; re-run step '{i.get('step')}'",
                    "GEN-INPUT-01",
                )
                continue
            inputs.append({"path": rel, "sha256": cur, "verification_sha256": vsha})
    return g, inputs


def _record_ok(
    ci: CheckInput, vrel: str, art_sha: str, memo: dict[str, bool]
) -> tuple[bool, str, str]:
    from tsl.core.clock import parse_iso
    from tsl.identity.verify import accept, facts_from

    p = ci.root / vrel
    if not vrel or not p.is_file():
        return False, "missing", ""
    raw = p.read_bytes()
    vsha = sha256_bytes(raw)
    if vrel in memo:
        return memo[vrel], "stale upstream", vsha
    try:
        rec = json.loads(raw.decode("utf-8"))
    except ValueError:
        memo[vrel] = False
        return False, "unreadable", vsha
    if rec.get("artifact_sha256") != art_sha:
        memo[vrel] = False
        return False, "does not match the artifact", vsha
    facts = ci.key_lookup(str(rec.get("key_id"))) if ci.key_lookup else None
    verdict, _ = accept(
        rec, parse_iso(str(rec.get("decided_at"))), [], facts_from(facts), check_roles=False
    )
    if verdict == "bad":
        memo[vrel] = False
        return False, "unsigned or signature invalid", vsha
    outcome = rec.get("outcome")
    if outcome not in ("PASS", "PASS-WITH-FINDINGS"):
        accepted = False
        if outcome == "ESCALATE" and ci.state is not None:
            st = next((s for s in ci.state["steps"] if s["id"] == rec.get("step")), None)
            accepted = bool(st and st.get("status") == "ACCEPTED")
        if not accepted:
            memo[vrel] = False
            return False, "not passed", vsha
    memo[vrel] = True
    for up in rec.get("inputs", []):
        uprel = str(up["path"])
        if not (ci.root / uprel).is_file() or sha256_file(ci.root / uprel) != up["sha256"]:
            memo[vrel] = False
            return False, "stale upstream", vsha
        uv = uprel[:-3] + ".verification.json"
        ok, _, usha = _record_ok(ci, uv, str(up["sha256"]), memo)
        if not ok or usha != up["verification_sha256"]:
            memo[vrel] = False
            return False, "stale upstream", vsha
    return True, "", vsha


# ------------------------------------------------------------------------------------ H7
def _log_entries(path: Path) -> list[dict[str, Any]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                out.append({"_bad": True})
    return out


def tool_log_sha(path: Path | None) -> str:
    if path is None or not path.is_file():
        return hashlib.sha256(b"").hexdigest()
    return sha256_bytes(path.read_bytes())


def _prefix_ok(data: bytes, recorded: str) -> bool:
    if hashlib.sha256(b"").hexdigest() == recorded:
        return True
    h = hashlib.sha256()
    for line in data.replace(b"\r\n", b"\n").splitlines(keepends=True):
        h.update(line)
        if h.hexdigest() == recorded:
            return True
    return False


def _in_attempt(e: dict[str, Any], ci: CheckInput) -> bool:
    """A log line of this step and attempt, made after the skill launched when that is known."""
    if ci.attempt is None or e.get("step") != ci.art.step or e.get("attempt") != ci.attempt["n"]:
        return False
    since = ci.attempt.get("skill_started_at")
    if not since:
        return True
    try:
        return parse_iso(str(e.get("ts"))) >= parse_iso(str(since))
    except ValueError:
        return True


def _tool_allowed(entry: dict[str, Any], allowed: list[str]) -> bool:
    tool = str(entry.get("tool"))
    if tool.startswith("mcp__"):
        return False
    if tool in ("Bash", "PowerShell"):
        from tsl.harness.commands import bash_allowed

        # The step runner's line carries its agent_type: only its tsl commands pass (B1).
        return bash_allowed(
            str(entry.get("target", "")),
            allowed,
            str(entry.get("agent_type") or ""),
            strict=tool == "PowerShell",
            # The hook's verdict on the whole command; the target is cut at 80 characters.
            strict_verdict=v if isinstance(v := entry.get("strict_ok"), bool) else None,
        )
    if tool == "NotebookEdit":
        return "Edit" in allowed
    return tool in allowed


def h7(ci: CheckInput) -> GateResult:
    from tsl.schemas.registry import errors

    g = GateResult("H7")
    if ci.standalone or ci.skill is None or ci.attempt is None:
        g.status = "skip"
        return g
    p = ci.tool_log
    if p is None or not p.is_file():
        g.fail("E-POL-05", "tool log missing", "GEN-TOOLS-01")
        return g
    data = p.read_bytes()
    for rec in ci.tool_log_prior:
        if not _prefix_ok(data, rec):
            g.fail("E-POL-05", "tool log altered (earlier lines changed)", "GEN-TOOLS-01")
            return g
    entries = _log_entries(p)
    for e in entries:
        if e.get("_bad") or errors("tool-log.v1", e):
            g.fail("E-POL-05", "tool log line does not parse", "GEN-TOOLS-01")
            return g
    for e in (e for e in entries if _in_attempt(e, ci)):
        if e["decision"] == "deny" and e.get("code") == "E-POL-06":
            # Refused before it ran (pre-tool _refuse, its only writer): logged to count
            # refusals, not a breach.
            continue
        if e["decision"] == "deny":
            g.fail(str(e["code"]), f"denied {e['tool']} recorded in the tool log", "GEN-TOOLS-01")
        elif not _tool_allowed(e, ci.skill.allowed_tools):
            if e["tool"] in ("Bash", "PowerShell") and e.get("read_only") is True:
                # Only read: a slip, not a breach. The step retries with this as feedback.
                g.fail(
                    "E-POL-06",
                    f"tool {e['tool']} ({str(e['target'])[:60]}) is outside skill "
                    f"{ci.skill.id}'s tools; "
                    "it only read, so retry using Read, Grep or Glob",
                    "GEN-TOOLS-01",
                )
            else:
                g.fail(
                    "E-POL-04",
                    f"tool {e['tool']} not permitted for skill {ci.skill.id}",
                    "GEN-TOOLS-01",
                )
    return g


# ------------------------------------------------------------------------------------ soft
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def soft_checks(ci: CheckInput, hits: list[detectors.Hit]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    art = ci.art
    body = art.doc.body if art.doc else art.text
    links = LINK.findall(body)
    rel_links = [x for x in links if "://" not in x and not x.startswith(("#", "mailto:"))]
    ext = [x for x in links if "://" in x]
    if rel_links:
        base = (ci.root / art.rel).parent
        ok = all(
            (base / x.split("#", 1)[0]).exists() or (ci.root / x.split("#", 1)[0]).exists()
            for x in rel_links
        )
        out.append({"id": "GEN-LINK-01", "pass": ok})
    if ext:
        from urllib.parse import urlparse

        ok = all(
            urlparse(x).scheme == "https" and (urlparse(x).hostname or "") in ci.link_hosts
            for x in ext
        )
        out.append({"id": "GEN-LINK-02", "pass": ok})
    out.append({"id": "GEN-SIZE-01", "pass": len(art.text.encode("utf-8")) <= 200 * 1024})
    if art.doc is not None:
        blocking = [u for u, b in _unknown_items(art.front) if b]
        if blocking:
            hs = headings(body)
            oq = next((h for h in hs if norm_title(h.title) == "open questions"), None)
            text = section_text(body, oq, hs) if oq else ""
            qlinks = {u.get("id"): u.get("question") for u in art.front.get("unknowns", []) or []}
            ok = all(u in text or (qlinks.get(u) or "~") in text for u in blocking)
            out.append({"id": "GEN-UNK-01", "pass": ok})
    if any(h.kind == "pii-soft" for h in hits):
        out.append({"id": "GEN-PII-02", "pass": False})
    return out


def injection_check(ci: CheckInput) -> tuple[dict[str, Any] | None, list[injection.InjectionHit]]:
    """SC-INJ-01 over the artifact and every declared input that exists (SEC-01 §6.2 L1)."""
    if ci.injection_markers is None:
        return None, []
    sources: list[tuple[str, str]] = [(ci.art.rel, ci.art.text)]
    for i in ci.expected_inputs:
        rel = str(i.get("path") or "")
        p = ci.root / rel
        if rel and p.is_file():
            sources.append((rel, p.read_text(encoding="utf-8", errors="replace")))
    entry, hits = injection.check(sources, ci.injection_markers)
    return entry, hits


def added_lines(diff: str) -> dict[str, str]:
    """{path: the lines a unified diff adds to it} for a diff made with a/ and b/ prefixes."""
    out: dict[str, list[str]] = {}
    cur: str | None = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            name = line[4:].strip()
            cur = name[2:] if name.startswith("b/") else None  # /dev/null: a deleted file
            if cur is not None:
                out.setdefault(cur, [])
        elif cur is not None and line.startswith("+"):
            out[cur].append(line[1:])
        elif line.startswith("diff --git "):
            cur = None
    return {k: "\n".join(v) for k, v in out.items()}


def code_added(ci: CheckInput) -> Callable[[], dict[str, str]] | None:
    """Lines the code step added, by repo-relative path, read once on first use (skill checks
    of kind values-in-code); None without a product change or clones (eval, CI)."""
    changes = ci.product_changes or []
    if not changes or not ci.clones:
        return None
    memo: dict[str, str] = {}
    done: list[bool] = []

    def get() -> dict[str, str]:
        if done:
            return memo
        from tsl.gitops.git import Git

        for c in changes:
            clone = ci.clones.get(str(c.get("repo")))
            if clone is None:
                continue
            # Explicit prefixes: a user's diff.noprefix must not hide the file names.
            raw = Git(Path(clone)).raw(
                "diff",
                "--no-color",
                "--no-ext-diff",
                "--src-prefix=a/",
                "--dst-prefix=b/",
                str(c["base_sha"]),
                str(c["tree_sha"]),
            )
            memo.update(added_lines((raw or b"").decode("utf-8", "replace")))
        done.append(True)
        return memo

    return get


def run_all(ci: CheckInput, h3_result: GateResult | None) -> CheckRun:
    env = CheckEnv(
        ci.art.front,
        ci.art.doc.body if ci.art.doc else "",
        ci.root,
        [str(i["path"]) for i in ci.expected_inputs if i.get("path")],
        {},
        {
            str(i["name"]): str(i["path"])
            for i in ci.expected_inputs
            if i.get("name") and i.get("path")
        },
        frozenset(((ci.state or {}).get("questions") or {}).get("answered_sha256", {}) or {}),
        code_added=code_added(ci),
        repos=frozenset(ci.repos),
    )
    skill_checks = run_declared(env, ci.skill.checks if ci.skill and ci.art.doc else None)
    g: dict[str, GateResult] = {}
    g["H7"] = h7(ci)
    g["H6"], inputs = h6(ci)
    g["H1"] = h1(ci)
    if g["H1"].codes and "E-H1-01" in g["H1"].codes:
        for k in ("H2", "H5"):
            g[k] = GateResult(k, "skip")
        g["H6"] = GateResult("H6", "skip") if not g["H6"].codes else g["H6"]
    else:
        g["H2"] = h2(ci, skill_checks)
        g["H5"] = h5(ci, skill_checks)
    g["H4"], hits = h4(ci)
    if ci.art.doc is not None:
        _skill_into(g["H4"], "H4", skill_checks)
        _skill_into(g["H1"], "H1", skill_checks)
    g["H3"] = h3_result or GateResult("H3", "skip")
    soft = soft_checks(ci, hits)
    inj_entry, inj_hits = injection_check(ci)
    if inj_entry is not None:
        soft.append(inj_entry)
    for o in skill_checks:
        if o.gate == "soft" and o.status != "skip":
            soft.append({"id": o.id, "pass": o.status == "pass"})
    return CheckRun(g, soft, inputs, tool_log_sha(ci.tool_log), skill_checks, inj_hits)
