# Truminds AI Skill Library — Coming-soon skill catalogue

Dec 14, 2026 · @Gaurav Saini

## 1. Document control

| Field | Value |
| --- | --- |
| Document | Coming-soon skill catalogue (proposal) |
| Status | Draft for review |
| Owner | Gaurav Saini |
| Approver | Puneet Singh Nanda |
| Related | [SDD-01 §12 Release-1 catalogue](../design/SDD-01-skill-authoring.md) · [SDD-02 Workflow orchestration](../design/SDD-02-workflow-orchestration.md) · [PRD](01-prd.md) |

**What this is:** 50 skills to show as **coming soon**. None of them is built yet. Each one is a single task that one role does, with inputs and one output artifact, like the 17 Release-1 skills in SDD-01 §12. Each one also names the workflow it would join: an existing workflow in `plugins/truminds/workflows/`, or a proposed new one (§4).

**Rules the list follows:**

- Ids are kebab-case and the two-letter codes are new. None of them repeats an id or code already in use (RR, SS, IA, DS, IM, UT, DT, TP, TA, TM, SC, PL, DF, UF, AR, ER, SR, CP).
- Roles and phases come only from the `agent_role` and `phase` enums in `schemas/skill-metadata.v1.json`.
- Inputs reuse existing artifact schemas (`intent.v1`, `stories.v1`, `design.v1`, `change.v1` and others) where they can. Output schemas marked *(new)* would need a schema in `schemas/` before the skill is built.

## 2. Catalogue

### 2.1 Business Analyst

| # | Skill id | Code | Title | Phase | Task | Inputs | Output | Workflow fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `acceptance-criteria-review` | AC | Acceptance criteria review | Requirements | Checks each Given/When/Then for testability, gaps and conflicts | `stories.v1` | `ac-review.v1` *(new)* | greenfield-feature, brownfield-change, quality-uplift: after `story-split` |
| 2 | `clarification-questions` | CQ | Clarification questions | Requirements | Turns Unknown and Assumed items into a short question list, one per stakeholder | `intent.v1`, `open-questions.v1` | `clarifications.v1` *(new)* | Any workflow, when `requirement-review` returns NEEDS-INPUT |
| 3 | `glossary-update` | GL | Glossary update | Requirements | Proposes new and changed glossary terms that a ticket introduces | `intent.v1`, glossary | `glossary-diff.v1` *(new)* | greenfield-feature, brownfield-change: after `requirement-review` |
| 4 | `business-rule-extraction` | BX | Business rule extraction | Requirements | Lists the business rules found in code and the context pack, each with its source | Context pack, product repos | `business-rules.v1` *(new)* | New: discovery |
| 5 | `backlog-refinement` | BR | Backlog refinement | Requirements | Groups, de-duplicates and orders a set of tickets, and flags any that are not ready | Several `ticket-snapshot.v1` | `backlog.v1` *(new)* | New: backlog-refinement |
| 6 | `traceability-matrix` | TX | Traceability matrix | Test | Links each requirement to its stories, tests and results, and lists the gaps | `intent.v1`, `stories.v1`, `test-plan.v1`, `test-result.v1` | `traceability.v1` *(new)* | quality-uplift, greenfield-feature: last step |
| 7 | `release-notes` | RN | Release notes | Operate | Writes user-facing release notes from the merged change and its stories | `change.v1`, `stories.v1` | `release-notes.v1` *(new)* | greenfield-feature, brownfield-change, brownfield-small: last step |

### 2.2 Solution Architect

| # | Skill id | Code | Title | Phase | Task | Inputs | Output | Workflow fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8 | `architecture-decision-record` | AD | Architecture decision record | Design | Writes an ADR, with options considered, for each significant choice in a design | `design.v1` | `adr.v1` *(new)* | greenfield-feature, brownfield-change: after `design` |
| 9 | `api-contract-design` | AP | API contract design | Design | Drafts the OpenAPI contract for the new and changed endpoints in a design | `design.v1`, `stories.v1` | `api-contract.v1` *(new)* + OpenAPI file | greenfield-feature, brownfield-change: after `design` |
| 10 | `data-model-design` | DM | Data model design | Design | Designs table and entity changes, with keys, constraints and indexes | `design.v1`, context pack | `data-model.v1` *(new)* | greenfield-feature, brownfield-change: after `design` |
| 11 | `migration-plan` | MP | Migration plan | Design | Plans the schema and data migration with order, backfill and rollback | `data-model.v1`, `impact.v1` | `migration-plan.v1` *(new)* | brownfield-change: after `data-model-design` |
| 12 | `nfr-review` | NF | Non-functional requirements review | Design | Checks a design against performance, availability, scale and cost targets | `design.v1`, `intent.v1` | `nfr-review.v1` *(new)* | greenfield-feature, brownfield-change: after `design` |
| 13 | `tech-debt-assessment` | TD | Tech debt assessment | Design | Ranks technical debt by risk and effort, with cited evidence | Context pack, product repos | `tech-debt.v1` *(new)* | New: tech-debt-review |
| 14 | `dependency-upgrade-plan` | DU | Dependency upgrade plan | Design | Plans a framework or library upgrade: breaking changes, order and risk | Lock files, context pack | `upgrade-plan.v1` *(new)* | New: dependency-upgrade |

### 2.3 Developer

| # | Skill id | Code | Title | Phase | Task | Inputs | Output | Workflow fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 15 | `code-review` | CR | Code review | Build | Reviews a diff for correctness, readability and conventions, with cited lines | Code diff, `change.v1` | `code-review.v1` *(new)* | brownfield-change, brownfield-small, greenfield-feature, defect-fix: after `implement` |
| 16 | `root-cause-analysis` | RC | Root cause analysis | Operate | Traces a triaged defect to the faulty code path and explains why it fails | `triage.v1`, product repos | `rca.v1` *(new)* | defect-fix: after `defect-triage` |
| 17 | `regression-test` | RT | Regression test | Build | Writes a failing test that reproduces the defect before the fix | `rca.v1` or `triage.v1` | Test code + `regression-test.v1` *(new)* | defect-fix: before `implement` |
| 18 | `pr-description` | PD | Pull request description | Build | Writes the PR title and body from the change, stories and test results | `change.v1`, `stories.v1`, `ut-result.v1` | `pr-description.v1` *(new)* | All workflows that run `implement`: last build step |
| 19 | `refactor-plan` | RF | Refactor plan | Design | Plans a safe refactor in small steps, each one with tests | `tech-debt.v1`, context pack | `refactor-plan.v1` *(new)* | New: tech-debt-review |
| 20 | `dependency-upgrade` | UP | Dependency upgrade | Build | Carries out an approved upgrade plan inside the change limits | `upgrade-plan.v1` | Code diff + `change.v1` | New: dependency-upgrade |
| 21 | `performance-profiling` | PF | Performance profiling | Operate | Reads profiler or APM output and ranks the hot spots, with code references | Profiler output, product repos | `perf-profile.v1` *(new)* | New: performance-investigation |

### 2.4 QA Engineer

| # | Skill id | Code | Title | Phase | Task | Inputs | Output | Workflow fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 22 | `test-data-design` | TG | Test data design | Test | Designs synthetic test data sets, with edge values, for each planned test | `test-plan.v1` | `test-data.v1` *(new)* + data files | quality-uplift, greenfield-feature: after `test-plan` |
| 23 | `exploratory-test-charter` | EC | Exploratory test charters | Test | Writes timeboxed exploratory charters for the risky areas of a set of stories | `stories.v1`, `impact.v1` | `test-charters.v1` *(new)* | quality-uplift, brownfield-change: after `test-plan` |
| 24 | `regression-suite-selection` | RS | Regression suite selection | Test | Picks the existing tests that a diff affects, and says why each one was picked | Code diff, test inventory | `test-selection.v1` *(new)* | brownfield-change, brownfield-small: after `implement` |
| 25 | `api-test-generation` | AT | API test generation | Test | Generates contract and negative tests from an API contract | `api-contract.v1` | Test code + `test-result.v1` | greenfield-feature: after `api-contract-design` |
| 26 | `flaky-test-analysis` | FT | Flaky test analysis | Test | Finds flaky tests in CI history and gives the probable cause of each | CI run history | `flaky-tests.v1` *(new)* | pipeline-check; new: test-health |
| 27 | `performance-test-plan` | PT | Performance test plan | Test | Turns NFR targets into load, soak and spike scenarios with pass thresholds | `nfr-review.v1`, `design.v1` | `perf-test-plan.v1` *(new)* | New: performance-investigation; greenfield-feature: after `test-plan` |
| 28 | `test-result-summary` | TR | Test result summary | Test | Summarises results against the acceptance criteria and gives a readiness verdict | `test-result.v1`, `ut-result.v1`, `stories.v1` | `test-summary.v1` *(new)* | quality-uplift: last step |

### 2.5 Security

| # | Skill id | Code | Title | Phase | Task | Inputs | Output | Workflow fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 29 | `dependency-vulnerability-review` | DV | Dependency vulnerability review | Build | Triages SCA findings by whether they are reachable and exploitable, and gives the fix version | SCA scan result, lock files | `vuln-review.v1` *(new)* | security-review; new: dependency-upgrade |
| 30 | `privacy-impact-assessment` | PI | Privacy impact assessment | Design | Maps personal data flows in a design and lists privacy risks and controls | `design.v1`, `data-model.v1` | `pia.v1` *(new)* | greenfield-feature, brownfield-change: after `threat-model` |
| 31 | `auth-review` | AZ | Authentication and authorisation review | Build | Checks authn and authz rules in the design and the code for gaps and bypasses | `design.v1`, code diff | `auth-review.v1` *(new)* | security-review; brownfield-change: after `secure-code-review` |
| 32 | `iac-security-review` | IS | Infrastructure-as-code security review | Operate | Finds misconfigurations in Terraform, Kubernetes and cloud templates | IaC files | `iac-review.v1` *(new)* | security-review, pipeline-check |
| 33 | `security-test-cases` | ST | Security test cases | Test | Turns each STRIDE threat into abuse cases and security tests | `threat-model.v1` | `security-tests.v1` *(new)* | greenfield-feature, brownfield-change: after `test-plan` |
| 34 | `pentest-finding-triage` | PN | Pentest finding triage | Operate | Checks external pentest findings against the code, rates them and drafts fix tickets | Pentest report, context pack | `pentest-triage.v1` *(new)* | security-review; feeds defect-fix |
| 35 | `compliance-control-mapping` | CM | Compliance control mapping | Operate | Maps controls (SOC 2, ISO 27001) to evidence in the repos and the run records | Control list, context pack, run states | `compliance-map.v1` *(new)* | New: compliance-evidence |

### 2.6 DevOps

| # | Skill id | Code | Title | Phase | Task | Inputs | Output | Workflow fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 36 | `release-readiness` | RD | Release readiness | Operate | Runs a go/no-go checklist over the tests, the security review, approvals and rollback | Run artifacts (`test-summary.v1`, `secure-review.v1`, `change.v1`) | `release-readiness.v1` *(new)* | greenfield-feature, brownfield-change: last step |
| 37 | `rollback-plan` | RB | Rollback plan | Operate | Writes the rollback steps and triggers for a change, including data | `change.v1`, `migration-plan.v1` | `rollback-plan.v1` *(new)* | brownfield-change: after `implement` |
| 38 | `observability-review` | OB | Observability review | Design | Checks that changed components have logs, metrics, traces and alerts | `design.v1`, context pack | `observability.v1` *(new)* | greenfield-feature, brownfield-change: after `design` |
| 39 | `runbook-authoring` | RU | Runbook authoring | Operate | Writes or updates the operational runbook for new and changed components | `design.v1`, `observability.v1` | `runbook.v1` *(new)* | greenfield-feature: after `release-readiness` |
| 40 | `ci-pipeline-authoring` | CI | CI pipeline authoring | Build | Writes or fixes CI configuration to address pipeline review findings | `pipeline-review.v1`, `tsl.yaml` | Config diff + `change.v1` | pipeline-check: after `pipeline-review` |
| 41 | `incident-postmortem` | IP | Incident postmortem | Operate | Builds the timeline, impact, contributing causes and actions from logs and notes | Incident notes, logs | `postmortem.v1` *(new)* | New: incident-review; deploy-failure: after `deployment-failure-analysis` |
| 42 | `cloud-cost-review` | CO | Cloud cost review | Operate | Finds the cost waste in IaC and billing exports and ranks savings by effort | Billing export, IaC files | `cost-review.v1` *(new)* | New: cloud-cost-review |

### 2.7 UX Designer

| # | Skill id | Code | Title | Phase | Task | Inputs | Output | Workflow fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 43 | `ux-copy-review` | UC | UX copy review | Design | Reviews labels, errors and empty states for clarity, tone and consistency | Figma file (MCP, read-only), glossary | `ux-copy.v1` *(new)* | ux-review: after `accessibility-review` |
| 44 | `design-system-conformance` | DC | Design system conformance | Design | Flags components and tokens that do not follow the design system, citing design node ids | Figma file (MCP, read-only), design tokens | `ds-conformance.v1` *(new)* | ux-review |
| 45 | `usability-heuristic-review` | UH | Usability heuristic review | Design | Scores screens against Nielsen's 10 heuristics, citing design node ids | Figma file (MCP, read-only) | `heuristics.v1` *(new)* | ux-review: after `ux-flow-review` |
| 46 | `design-to-code-check` | DQ | Design-to-code check | Test | Compares built screens with the Figma design and lists visual drift | Figma file, screenshots of the built UI | `design-drift.v1` *(new)* | greenfield-feature: after `implement` (UI changes only) |

### 2.8 Delivery Manager

| # | Skill id | Code | Title | Phase | Task | Inputs | Output | Workflow fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 47 | `sprint-planning` | SP | Sprint planning | Requirements | Fits sized stories into sprints within capacity and the dependencies between them | `estimate.v1`, team capacity | `sprint-plan.v1` *(new)* | estimate: after `estimate-review` |
| 48 | `risk-register` | RK | Risk register | Operate | Collects delivery, technical and security risks from runs, with owner and mitigation | Run states, `open-questions.v1`, `threat-model.v1` | `risk-register.v1` *(new)* | New: delivery-review |
| 49 | `stakeholder-update` | SU | Stakeholder update | Operate | Turns a status report into a plain-language update for business readers | `status.v1`, `risk-register.v1` | `stakeholder-update.v1` *(new)* | New: delivery-review: after `status-report` |
| 50 | `retrospective-insights` | RE | Retrospective insights | Operate | Finds patterns in run outcomes over a period (retries, escalations, slow steps) | Run states, review results | `retro.v1` *(new)* | New: delivery-review |

### 2.9 Count by role and phase

| Role | Requirements | Design | Build | Test | Operate | Total |
| --- | --- | --- | --- | --- | --- | --- |
| Business Analyst | 5 | – | – | 1 | 1 | 7 |
| Solution Architect | – | 7 | – | – | – | 7 |
| Developer | – | 1 | 4 | – | 2 | 7 |
| QA Engineer | – | – | – | 7 | – | 7 |
| Security | – | 1 | 2 | 1 | 3 | 7 |
| DevOps | – | 1 | 1 | – | 5 | 7 |
| UX Designer | – | 3 | – | 1 | – | 4 |
| Delivery Manager | 1 | – | – | – | 3 | 4 |
| **Total** | **6** | **13** | **7** | **10** | **14** | **50** |

## 3. How they extend the current workflows

| Workflow | Current steps | Coming-soon steps it could add |
| --- | --- | --- |
| greenfield-feature | RR → SS → DS → TM → IM → UT → SC → TP | AC, GL, AD, AP, DM, NF, OB, PI, CR, PD, TG, AT, ST, PT, DQ, TX, RD, RN, RU |
| brownfield-change | RR → SS → IA → DS → TM → IM → UT → SC → TP | AC, AD, DM, MP, NF, OB, PI, CR, RS, AZ, PD, EC, ST, RB, RD, RN |
| brownfield-small | CP → IM → UT → SC | CR, RS, PD, RN |
| defect-fix | DT → IM → UT | RC, RT (before IM), CR, PD |
| quality-uplift | RR → SS → TP → TA | AC, TG, EC, TR, TX |
| estimate | ER | SP |
| security-review | TM | DV, AZ, IS, PN |
| pipeline-check | PL | CI, FT, IS |
| deploy-failure | DF | IP |
| ux-review | UF → AR | UH, DC, UC |

## 4. Proposed new workflows

| Workflow id | Steps (in order) | Trigger |
| --- | --- | --- |
| `discovery` | BX → TD | A new system is onboarded or its context pack is refreshed |
| `backlog-refinement` | BR → AC → CQ | Before sprint planning |
| `tech-debt-review` | TD → RF → IM → UT → CR | A debt ticket |
| `dependency-upgrade` | DV → DU → UP → UT → RS | An SCA alert or an end-of-life notice |
| `performance-investigation` | PF → NF → PT | A performance defect or an SLO breach |
| `test-health` | FT → RS | A rise in CI failures |
| `incident-review` | IP → RC → RK | After an incident |
| `compliance-evidence` | CM → IS | Before an audit |
| `cloud-cost-review` | CO | Monthly |
| `delivery-review` | SR → RK → SU → RE | End of sprint |

## 5. Showing "coming soon" in the product

**Chosen for now: portal only.** The 50 skills are static content in `portal/src/content/coming-soon-skills.ts`. The Skills page adds them at the end of the same card grid (business view) and the same table (engineer view), each with a "Coming soon" badge, filtered by the same search and role. They have no detail page, so they are not links. They are not in the capability map. The page headings carry no skill counts. Keep that file in step with §2 by hand. When a skill is built, delete its entry: `coming-soon-skills.test.ts` fails while an id is also a folder in `plugins/truminds/skills`.

The fuller route below is a proposal only. Nothing in it is built.

- `lifecycle_status` in `schemas/skill-metadata.v1.json` has only `draft`, `pilot`, `production` and `deprecated`. A coming-soon skill needs a new value (proposed: `planned`), or a separate list that the catalogue API reads without a `skill.yaml`.
- `tsl` must refuse to run a `planned` skill, and a workflow must not use one as a step until the skill reaches `draft`.
- The insights read API (`/v1/skills`, `/v1/capability-map`) would accept `planned` in its status filter. The portal would add a "Coming soon" word to `skillStatus` in `portal/src/lib/status.ts`, so the status shows as an icon plus a word (TC-POR-007).
- When a skill is picked up, it starts at `draft` as SDD-01 §7 says, with the full folder layout of SDD-01 §2.

## 6. Open items

| # | Item | Owner |
| --- | --- | --- |
| 1 | Approve or cut the list, and choose the order to build them in | Puneet Singh Nanda |
| 2 | Decide how to model "coming soon": a `planned` status, or a separate list (§5) | Abhishek Verma, Ekjot Singh |
| 3 | Confirm that `code-review` (CR) does not overlap `secure-code-review` (SC): CR covers correctness and SC covers security | Abhishek Verma, Ekjot Singh |
| 4 | Define the *(new)* output schemas before each skill is built | Skill owner per skill |
