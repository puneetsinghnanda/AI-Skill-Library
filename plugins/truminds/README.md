# truminds — the Truminds AI Skill Library plugin for Claude Code

The `truminds` plugin brings the Release-1 SDLC skills, the workflows that chain them and the quality-harness hooks
into Claude Code. It runs only in **local** sessions of the Claude desktop app (Code tab) or the Claude Code CLI on a
company seat (C-16), natively on Windows (C-17). There are no Claude API calls. Every pass or fail decision is made
by code in `tsl` (SDD-04); the model only proposes.

## Layout

```text
plugins/truminds/
├─ .claude-plugin/plugin.json      name truminds; version must equal the tsl version (SDD-05 §3.2, §7.1)
├─ skills/
│  ├─ run, resume, status, eval, improve, context-draft    command skills: /truminds:<name> (registry §3.2)
│  ├─ review/                      harness review step; forks truminds:reviewer (SDD-05 §4.4)
│  └─ <17 SDLC skills>/            SKILL.md, skill.yaml, rubric.md, checks.yaml, CHANGELOG.md, evals/ (SDD-01)
├─ agents/reviewer.md              read-only reviewer subagent (Read, Grep, Glob)
├─ hooks/hooks.json                SessionStart, PreToolUse (2), PostToolUse, SessionEnd → bin/tsl-hook
├─ bin/tsl-hook, bin/tsl-hook.cmd  hook launcher: version check, stdin pipe, fail-closed/fail-open rules
├─ workflows/<id>.workflow.yaml    workflow.v1 files (SDD-02)
├─ role-packs/<role>/role-pack.yaml  one role pack per agent: skills, rubrics, default workflows (SDD-01 §11.3, proposed)
├─ policy/policy.yaml              org policy.v2 read by the pre-tool and pre-mcp hooks (SDD-05 §6.4)
├─ policy/injection-markers.yaml   SC-INJ-01 phrase list read by `tsl verify` (SEC-01 §6.5)
├─ verifiers/<id>/                 H3 verifier profiles: profile.yaml + Dockerfile (SDD-03 §5.5; see verifiers/README.md)
└─ tests/                          structural, deny-list and hook-launcher tests (pytest)
```

Pods are not part of the plugin: they live at the repository root in `pods/<id>/` because Claude Code never needs
them at run time (SDD-10 §3.1). The spike plugin lives in `spikes/` (SDD-05 §8).

## Install

**Pilot (now):** there are no GitHub releases yet. Install and update `tsl` and the plugin from the library clone:
[team setup guide §5 and §7](../../docs/testing/team-setup-guide.md#5-install-tsl-connected-to-the-test-environment-everyone-once),
updates in [§7a](../../docs/testing/team-setup-guide.md#7a-update-to-a-new-version).

**Production (once releases are published):** IT force-enables the plugin through managed settings
(`managed-settings/`, SDD-05 §6). Engineers cannot switch it off. Then install `tsl` at the same version:

```bash
uv tool install "truminds-tsl @ <release wheel URL for v<plugin version>>"
tsl doctor
tsl login
```

**Development seats only** (production managed settings block this, see DEV-01 §5):

```bash
claude plugin marketplace add ./                      # from the repository root
claude plugin install truminds@truminds-skill-library
uv tool install --editable ./tsl --force              # tsl version must equal plugin.json version
```

Open the desktop app, Code tab, **Local** session on a companion repo, and type `/truminds:status`.

## Commands

| Command | First thing it does (runs as code before the model reads the skill) |
| --- | --- |
| `/truminds:run <workflow> <ticket> [ticket-file] [--driver skill\|mod]` | `` !`tsl state start $ARGUMENTS --json --exit-zero` ``, then the SDD-02 §7 loop |
| `/truminds:resume <run_id>` | `` !`tsl state resume $0 --json` ``, then the same loop |
| `/truminds:status [run_id]` | `` !`tsl state show $0 --json` `` |
| `/truminds:eval <skill> [version]` | `` !`tsl eval plan $0 --json` `` |
| `/truminds:improve <skill>` | `` !`tsl improve plan $0 --json` `` |
| `/truminds:context-draft <section>` | `` !`tsl context draft-prepare $0 --json` `` |

Every command skill sets `disable-model-invocation: true`, so only a person typing the command starts it.

### Mods (Claude Code with Mods on; optional)

`hooks/register.tsx` adds two Mods. They only display and pass arguments to `tsl`, and
`/truminds:status` and `tsl gate` do the same work where Mods are off, in Copilot or in Cursor.

| Mod | What it does |
| --- | --- |
| `/tsl-gate [run_id [decision] [comment]]` | Runs `tsl gate`; `tsl` decides, signs and pushes |
| Progress panel, `/tsl-panel` | A pane, "Truminds run", for the run of this session: each step with its band (High, Medium, Low), the current step and attempt, what a paused run waits on with the command to type, and the open questions. It opens by itself when a run starts in a terminal at least 144 columns wide; `/tsl-panel` opens it at any width. It reads `tsl state show --progress --json` (local, read only) after each `tsl` command, each turn and each `/tsl-gate`, and every 30 s while the run waits for an approval. When `tsl` is slow or missing it keeps the last answer, marked "as of", and never holds up the session |

Step driver: by default (`skill`) every step runs in the session. `TSL_DRIVER=mod`, set before
`tsl state start`, lets the Mod run the forked steps in the background instead; it is opt-in
and needs Mods on. Without the Mod such a run waits at the first forked step until you run
`tsl next <run> --take-over`.

## SDLC skills (SDD-01 §12)

| Skill | Code | Role | Phase | Output | Version | Status | Eval cases |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `requirement-review` (reference, SDD-01 §13) | RR | business-analyst | requirements | `intent.v1` | 1.2.0 | pilot | 13 |
| `change-plan` | CP | business-analyst | design | `change-plan.v1` | 1.1.0 | pilot | 14 |
| `story-split` | SS | business-analyst | requirements | `stories.v1` | 1.2.0 | production | 15 |
| `impact-analysis` | IA | solution-architect | design | `impact.v1` | 1.3.0 | production | 14 |
| `design` | DS | solution-architect | design | `design.v1` | 1.7.0 | production | 15 |
| `implement` | IM | developer | build | code + `change.v1` | 1.1.0 | production | 13 |
| `unit-test` | UT | developer | build | tests + `ut-result.v1` | 1.1.0 | production | 13 |
| `defect-triage` | DT | developer | operate | `triage.v1` | 1.0.1 | production | 10 |
| `test-plan` | TP | qa-engineer | test | `test-plan.v1` | 1.1.0 | production | 13 |
| `test-automation` | TA | qa-engineer | test | test code + `test-result.v1` | 1.0.1 | pilot | 10 |
| `threat-model` | TM | security | design | `threat-model.v1` | 1.1.0 | production | 13 |
| `secure-code-review` | SC | security | build | `secure-review.v1` | 1.1.0 | production | 13 |
| `pipeline-review` | PL | devops | operate | `pipeline-review.v1` | 1.0.1 | pilot | 10 |
| `deployment-failure-analysis` | DF | devops | operate | `deploy-failure.v1` | 1.0.1 | pilot | 10 |
| `ux-flow-review` | UF | ux-designer | design | `ux-flow.v1` | 1.0.1 | pilot | 10 |
| `accessibility-review` | AR | ux-designer | design | `a11y.v1` | 1.0.1 | pilot | 10 |
| `estimate-review` | ER | delivery-manager | requirements | `estimate.v1` | 1.0.1 | production | 10 |
| `status-report` | SR | delivery-manager | operate | `status.v1` | 1.0.1 | production | 10 |

Every SDLC skill body starts with the input check `` !`tsl verify $0 --inputs --json` `` and has the sections Job,
Inputs, Rules, Method, Output, If this is a retry and Hand-over (SDD-01 §3.2). Status is the Release-1 target status
from SDD-01 §12; `requirement-review` and `change-plan` are `pilot` (promoted 17 Dec 2026 without a signed eval
result; see their CHANGELOGs). **Every SDLC skill has 10 eval
cases** with the SDD-01 §10.3 mix (at least 4 normal in 2 or more systems, 2 edge, 1 conflict, 1 adversarial,
1 forbidden-content), checked by `test_eval_case_mix_follows_sdd01_10_3`. EC-04 to EC-10 of the 16 non-reference
skills were added for traceability GAP-03 (PATCH bump each); no signed eval result exists yet (SKL-V13).
All eval data is invented: the sample order system, a support-ticket system and a library-loan system. Fake secrets use the reserved `FAKE-KEY-*` pattern (SDD-01 §10.4), inside `evals/**` only.

## Role packs (SDD-01 §11.3, proposed)

`role-packs/<role>/role-pack.yaml` (`role-pack.v1`) defines each of the eight agents: the skills whose `skill.yaml`
`agent` is that role, the rubric of each, and the role's default workflows. Pods link to a role pack through
`agents[].role`; a skill a pod lends to another role is listed in `cross_role_skills` (SDD-10 §3.4). Role packs do not
install or hide skills: the one force-enabled plugin ships all of them. They start at `draft` and are a proposal
until Puneet confirms they are still wanted (SDD-01 O-11). `tests/test_role_packs.py` checks RP-V01 to RP-V06 and
RP-V08.

| Role pack | Skills | Default workflows |
| --- | --- | --- |
| `business-analyst` | requirement-review, story-split | brownfield-change, greenfield-feature |
| `solution-architect` | impact-analysis, design | brownfield-change, greenfield-feature |
| `developer` | defect-triage, implement, unit-test | brownfield-change, brownfield-small, defect-fix |
| `qa-engineer` | test-plan, test-automation | brownfield-change, quality-uplift |
| `security` | threat-model, secure-code-review | brownfield-change, security-review |
| `devops` | pipeline-review, deployment-failure-analysis | pipeline-check, deploy-failure |
| `ux-designer` | ux-flow-review, accessibility-review | ux-review |
| `delivery-manager` | estimate-review, status-report | estimate (`status-report` is in no workflow, SDD-01 O-14) |

## Workflows (SDD-02, Doc 3 §7.1)

| Workflow | Steps | Gates | Kind | Status |
| --- | --- | --- | --- | --- |
| `brownfield-change` | req → split → impact → design → G-design → threat → impl → ut → secrev → tplan → PR | G-design, PR review | delivery | pilot |
| `brownfield-small` | plan → impl → (ut ‖ secrev) → PR | PR review | delivery | pilot |
| `greenfield-feature` | req → split → design (intent baseline) → G-design → threat → impl → ut → secrev → tplan → PR | G-design, PR review | delivery | pilot |
| `defect-fix` | triage → impl → ut → PR | PR review | delivery | production |
| `ux-review` | uxflow → a11y → G-ux-comments | comment approval | read_only | pilot |
| `estimate` | est | none | read_only | production |
| `quality-uplift` (proposed, SDD-10 §4.2) | req → split → tplan → tauto → PR | PR review | delivery | draft |
| `security-review` (proposed) | threat → G-threat-review | threat review | read_only | draft |
| `pipeline-check` (proposed) | pipe | none | read_only | draft |
| `deploy-failure` (proposed) | dfa | none | read_only | draft |

`brownfield-change` is SDD-02 §4 verbatim plus the `status` field that registry §10 row 24 made required. A
workflow's status is never above the lowest status of its skills (SDD-01 §7), so `brownfield-change`,
`greenfield-feature` and `brownfield-small` are `pilot`, like `requirement-review` and `change-plan`. The four proposed workflows exist so the Quality and Security Pod resolves
(POD-V04); SDD-02 has not confirmed them (SDD-10 O-03).

## Choosing a workflow: brownfield-change or brownfield-small

`brownfield-small` is the short variant of `brownfield-change`. It has 5 steps instead of 9: one `change-plan` step does the requirement review, acceptance criteria and design, and is the only step that asks the engineer (all questions in one round). Start it with `/truminds:run brownfield-small <ticket> [ticket-file]`. Its status is pilot.

**Use `brownfield-small` when all of these hold:**

- The ticket fits in one story (one user-visible behaviour, about 6 acceptance criteria or fewer).
- It changes existing modules only: a field, a rule, a message, a page section or an endpoint's response.
- It needs no DB migration or schema change.
- It touches no login, roles, permissions, tokens or secrets, and handles no new personal data.
- It adds no new service, queue, external API or dependency.
- The blast radius is known: one or two modules, no shared query or contract used by many callers.

**Use `brownfield-change` when any of these hold:**

- The ticket splits into more than one story, or spans several teams or repos.
- It changes data shape: a migration, a new table or column, or a change to a shared query or public API contract (impact-analysis is needed).
- It changes security: auth, access rules, input from new sources, new personal or health data, a new external call (threat-model is needed).
- A release, client or audit needs a test plan.
- You are unsure. Default to `brownfield-change`.

**What `brownfield-small` skips and what covers it:**

| Skipped step | What covers it |
| --- | --- |
| impact-analysis | design reads the module map, architecture and API inventory itself |
| threat-model | secure-code-review still reviews the code |
| test-plan | unit-test covers a small change |

**Switching mid-run:** if the change plan needs more than one deliverable, or finds a schema, auth or contract change, stop and start again on `brownfield-change`. Nothing checks this automatically yet.

## Hooks and the launcher (SDD-05 §5)

`hooks.json` is SDD-05 §5.2 unchanged. Every hook runs `bin/tsl-hook <event>`, which:

1. finds `tsl` (PATH, then `~/.local/bin/tsl`);
2. checks `tsl --version` equals `version` in `.claude-plugin/plugin.json`;
3. pipes the hook JSON on stdin to `tsl hook <event>` and passes its stdout through unchanged;
4. stops `tsl` at its own deadline (12 s session hooks, 8 s pre-tool and pre-mcp, 85 s post-write), just under the
   `hooks.json` timeouts, so the launcher and not Claude Code decides what a slow `tsl` means (spike S-15);
5. applies SDD-05 §5.4 when `tsl` is missing, outdated, crashes or times out:

| Hook | Inside a run | Outside a run |
| --- | --- | --- |
| pre-tool, pre-mcp | deny with `E-HOOK-01` and the install command (fail closed) | allow: exit 0, no output (fail open) |
| post-write | allow, `systemMessage` warning (fail open) | same |
| session-start, session-end | missing or wrong version: `systemMessage` with the install command; crash or timeout: ignored, logged | same |

"Inside a run" means a run lock file `runs/active/<ticket>__<workflow>.lock` exists (registry §8). The launcher
finds it through this session's index `~/.truminds/sessions/<session_id>.json` (SDD-04 §6.14), or by walking up
from the hook's `cwd` to the companion repo root (the folder with `tsl.yaml`) and looking in `runs/active/`. Failures
the launcher handles are logged as one line in `~/.truminds/logs/hook.log`; `tsl` itself logs the normal path.
`TSL_HOOK_BUDGET_S` can only lower the deadline (used by the tests); nothing switches a check off.

`bin/tsl-hook` is POSIX sh (dash, bash, macOS sh, Git Bash) and shellcheck-clean. `bin/tsl-hook.cmd` is the cmd.exe
fallback with the same contract; its logic runs in Windows PowerShell because cmd.exe has no timeout or JSON parser.

## Tests

```bash
cd plugins/truminds/tests
uv run --python 3.12 pytest          # about 1 970 tests, about 25 s
uv run --python 3.12 ruff check .
```

| File | What it checks |
| --- | --- |
| `test_structure.py` | Every YAML, JSON and markdown front matter with a `schema:` key validates against `schemas/`; plugin and marketplace manifests; `hooks.json` = SDD-05 §5.2; reviewer and `review` skill; command skills from registry §3.2 have `disable-model-invocation: true` and their exact `tsl` preamble; SDLC SKILL.md template (SKL-V01, V04, V05, V07, V09, V11); catalogue = SDD-01 §12; eval cases, every referenced input file, JMESPath and regex in assertions; `requirement-review` EC-01..EC-10 and examples; `brownfield-change` = SDD-02 §4; workflow skill ranges, graph and input bindings (E-WFL-02..04); pods (POD-V01, V03..V05, V07..V12); plugin version = `tsl` version (skipped when `tsl` is absent) |
| `test_denylist.py` | No secrets, no fake key outside `evals/**`, no personal data, no networking-domain wording, and no client names (hashed n-grams against `TRUMINDS_DENYLIST_FILE`, a list kept outside the repo; skipped when not set) |
| `test_verifiers.py` | Verifier profiles validate, folder = id, image by digest with the workflow's name, only `prepare` has network, every profile named by SDD-03, SDD-06, the plugin or an example `tsl.yaml` exists, every container step a skill uses is in every profile, Dockerfile lint (hadolint when installed, else built-in), workflow wiring; real builds only with Docker and `VERIFIER_BUILD=1` |
| `test_tsl_hook.py` | `bin/tsl-hook` under sh, dash and bash with a fake `tsl` on PATH: version mismatch, missing, crash and timeout, each in a run (deny `E-HOOK-01`) and out of a run (allow) for pre-tool and pre-mcp; post-write fail open; session warnings; stdin and stdout pass-through; session-index route; log line; no temp files left |
| `test_tsl_gate_mod.py` | The Mods module under Node (22.6 or newer, else skipped) with a fake host: `/tsl-gate` argument parsing and output; the progress panel's reading of `tsl`'s answer, the rows it draws, which Bash commands refresh it, one refresh at a time, the approval poll, and that a slow or missing `tsl` never holds up a hook. `panel.test.tsx` draws the pane through the engine on terminal and desktop: run `claude plugin test plugins/truminds` locally (not in CI) |

The `.cmd` launcher is not exercised in CI here (no Windows runner); TC-HK-007 covers it on Windows.

## Traceability

| Source | Implemented in |
| --- | --- |
| SDD-05 §3.1, §3.2, §3.3 | layout, `.claude-plugin/plugin.json`, `/.claude-plugin/marketplace.json` |
| SDD-05 §4.1, §4.2; SDD-02 §7 | `skills/run`, `skills/resume`, `skills/status`, `skills/eval`, `skills/improve` |
| SDD-06 §6.4 | `skills/context-draft` |
| SDD-05 §4.3, §4.4 | `agents/reviewer.md`, `skills/review` |
| SDD-05 §5.2, §5.4; SDD-04 §6.14 | `hooks/hooks.json`, `bin/tsl-hook`, `bin/tsl-hook.cmd`, `tests/test_tsl_hook.py` |
| SDD-05 §6.4 | `policy/policy.yaml` |
| SEC-01 §6.5 | `policy/injection-markers.yaml` |
| SDD-03 §5.5; SEC-01 §5.5, §7.1, §8.4; OPS-03 §2.1 | `verifiers/<id>/`, `tests/test_verifiers.py` |
| SDD-01 §2–§10, §13 | `skills/requirement-review/**` |
| SDD-01 §12; SDD-03 §5.4 | `skills/<16 skills>/**` |
| SDD-01 §10.3, §10.4 | `skills/*/evals/cases/EC-01`…`EC-10`; `tests/test_structure.py::test_eval_case_mix_follows_sdd01_10_3` |
| SDD-01 §11.3 (proposed) | `role-packs/<role>/role-pack.yaml`, `tests/test_role_packs.py` |
| SDD-01 §14.1 (subset), TST-01 §2.6 | `tests/test_structure.py` |
| SDD-02 §3, §4; Doc 3 §7.1 | `workflows/*.workflow.yaml` |
| SDD-10 §3, §4 | `/pods/<id>/` |
| C-09, T-01, SDD-01 §10.4, SDD-11 §7.3 | `tests/test_denylist.py` |
| SDD-05 §8.1 | `/spikes/` |

## Gaps and conflicts (flagged, not worked around)

- Resolved (registry §10 #44): `brownfield-change` now pins `requirement-review@^1.0` and binds `intent_baseline`,
  matching SDD-01 §13.1; SDD-02 §4 was updated to the same values.
- Status: SDD-01 §12 says every skill starts at `draft`; this build sets the Release-1 target status as instructed,
  which needs signed eval results (SDD-01 §7.1). The 10 cases now exist; the signed results do not. No `*.eval-result.json` is
  committed; only `tsl eval run` on a seat can produce one.
- SDD-01 names the artifact file after the output (`intent.md`); SDD-02 and registry §8 name it after the step
  (`req.md`). `tsl next` decides the path; `skill.yaml` keeps SDD-01's `file`.
- To let the proposed Quality and Security workflows bind, `design`, `implement`, `test-plan` and `threat-model`
  declare some upstream artifacts as optional (`required: false`); SDD-10 O-03 must confirm.
- SDD-03 check kinds have no cross-file parameter; checks that need an input artifact use `$.inputs.<name>` and the
  secure-code-review scan lookup uses `{ticket}`/`{run_id}` placeholders. SDD-03 owners must confirm.
- `/truminds:run` cannot pass `--pod` (E-POD-01) because its preamble is fixed to `$0 $1` (SDD-05 §4.2).
- `/truminds:context-draft` calls `tsl context build --check --sections`, a flag SDD-04 §6.15 does not list.
- SDD-05 §5.4 says hook log lines go to `~/.truminds/hook.log`; SDD-04 §6.14 and registry §8 use `logs/`. The launcher
  uses `~/.truminds/logs/hook.log`. It cannot queue `hook.decision` events itself (the outbox needs `tsl`).
