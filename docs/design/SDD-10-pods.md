# SDD-10 · Pods

| Field | Value |
| --- | --- |
| ID | SDD-10 |
| Status | Draft for owner review |
| Owner | Abhishek Verma, Ekjot Singh |
| Approver | Puneet Singh Nanda |
| Related docs | [Doc 1 PRD](../product/01-prd.md) §6, D-04, OQ-16 · [Doc 2 Personas and Stories](../product/02-personas-and-stories.md) §2, US-22 · [Doc 3 Architecture](../architecture/03-architecture.md) §7, §9 · [Doc 4 Design and UX](../ux/04-design-and-ux.md) §2.0.3 · [Doc 5 API and Rules](../architecture/05-api-and-rules.md) §3.3, §5.3 · [Doc 6 Constraints](../product/06-constraints.md) X-04, X-13 · [SDD-08 Telemetry and Insights](SDD-08-telemetry-insights.md) · [SDD-09 Web portal](SDD-09-web-portal.md) · [Pods change spec](../pods-change/PODS-CHANGE-SPEC.md) and [pod data](../pods-change/pods.json) · [Pod designs](../pods-change/design/index.html) · [Readiness tracker](../planning/readiness-tracker.md) Q6, Q8 (feature F11) |

## 1. Scope

### 1.1 What this document decides

- What a pod is, as a file (`pod.v2`): a forward-deployed Truminds engineering team, its roles, the AI Skill Library skill areas it uses and the business problems it solves.
- Where pod files live and how they are validated.
- The pod catalogue: the five forward-deployed pods (§4).
- How a run is attributed to a pod.
- What each persona sees about pods in the portal.
- The pod builder, as a Phase 3 preview only.

This version replaces the `pod.v1` model (AI agents, workflows, people accountable, best-fit criteria, status and versions). `pod.v1`, its four pods and their tables are removed (§8.2).

### 1.2 What it does not decide

| Topic | Owner document |
| --- | --- |
| Skill format and catalogue | [SDD-01](SDD-01-skill-authoring.md) |
| Workflow files and the run loop | SDD-02 |
| Database tables and catalogue sync job (this document proposes the pod table) | SDD-08 |
| Read API and screens (this document proposes the pod endpoints) | SDD-09 |
| `tsl.yaml` and companion repo lifecycle | SDD-12 |
| Pod accent colours and photos | The portal (`portal/src/content/pods.ts`), keyed by pod id |

### 1.3 Ground rules

- A pod is **catalogue content**. It never runs anything. Runs start from workflows, locally, with `/truminds:run` (C-01, X-01).
- A pod is a team of people backed by reusable skills, never AI headcount (D-04).
- Pod copy is supplied by Truminds and stored word for word. Code and tests never reword it.
- The pod builder UI is not built in Release 1 (X-04, US-22).
- Pod files and pod pages hold no client names, ticket ids, repository names or hand-written metrics (C-09, X-13).

## 2. Concepts

A **pod** is a forward-deployed Truminds engineering team for one kind of problem. It has:

- **team**: the human roles in the pod, in display order. The first role leads the pod.
- **skill library**: one sentence on the reusable skills from the Truminds AI Skill Library that the team uses, and the skill areas that sentence names. Skill areas are display text, not skill ids: a pod does not pin skills.
- **business problems**: the client problems the pod is built for.

```mermaid
erDiagram
  POD ||--|{ TEAM_ROLE : "team (ordered)"
  POD ||--|| SKILL_LIBRARY : "summary + skill areas"
  POD ||--|{ BUSINESS_PROBLEM : solves
  RUN }o--o| POD : "attributed to (optional)"
```

## 3. Pod definition schema (`pod.v2`)

### 3.1 Location

```text
pods/
  <pod-id>/
    pod.yaml        # pod.v2, the only file in the folder
```

`schemas/pod.v2.json` is the schema. The pod id is the folder name and matches `^[a-z][a-z0-9-]{2,35}-pod$`, the same pattern as `run.started.pod` and `run-state.pod`.

### 3.2 Example

```yaml
# SDD-10 §3. Copy is word for word from docs/pods-change/pods.json; do not reword it.
schema: pod.v2
id: qa-agentic-workflow-pod
order: 5
name: QA Agentic Workflow Pod
short_name: QA Agentic Workflow
description: A forward-deployed engineering team that uses AI agents and intelligent automation to plan, generate, execute and continuously improve software testing and quality engineering.
team:
- Forward Deployed Engineering (FDE) Lead
- QA Solution Architect
- ...
skill_library:
  summary: Reusable skills for requirement analysis, test case generation, ... — embedded into the team's engineering workflows.
  skills:
  - Requirement analysis
  - Test case generation
  - ...
business_problems:
- Manual testing slowing down software releases.
- ...
```

### 3.3 Field reference

| Field | Type | Rule |
| --- | --- | --- |
| `schema` | const | `pod.v2` |
| `id` | string | Pod id pattern (§3.1); equals the folder name |
| `order` | integer | 1–99; catalogue display position, unique across pods |
| `name` | text | ≤ 80 characters |
| `short_name` | text | ≤ 40; the tab label on the Business home page |
| `description` | text | ≤ 400 |
| `team` | text[] | 1–12 unique roles, each ≤ 80; the first role leads the pod |
| `skill_library.summary` | text | ≤ 400 |
| `skill_library.skills` | text[] | 1–12 unique skill areas, each ≤ 60, each named in the summary |
| `business_problems` | text[] | 1–12, each ≤ 200 |

Text fields must contain a non-space character. The schema is closed (`additionalProperties: false`).

## 4. Pod catalogue

| Order | Id | Name | Roles | Skill areas | Problems |
| --- | --- | --- | --- | --- | --- |
| 1 | `application-modernization-pod` | Enterprise Application Modernization Pod | 6 | 6 | 6 |
| 2 | `enterprise-ai-engineering-pod` | Enterprise AI Engineering Pod | 7 | 6 | 6 |
| 3 | `embedding-agentic-workflow-pod` | Embedding Agentic Workflow Pod | 7 | 6 | 6 |
| 4 | `digital-twin-workflow-pod` | Digital Twin Workflow Pod | 8 | 6 | 6 |
| 5 | `qa-agentic-workflow-pod` | QA Agentic Workflow Pod | 7 | 6 | 7 |

The source of the copy is [`docs/pods-change/pods.json`](../pods-change/pods.json). "Enterprise Application Modernization" is shortened to `application-modernization-pod` because the full name is longer than the id pattern allows. Pods have no status: everyone, Business and Engineer, sees all five.

## 5. Run attribution

Attribution is optional and for reporting only ("Most-used pods", "Active runs of this pod").

| Item | Design |
| --- | --- |
| At run start | `tsl state start --pod <id>` records the pod. `/truminds:run` does not pass `--pod`, so runs started from the plugin have no pod |
| Recorded where | `state.json` `pod`; the optional `run.started` body field `pod` (SDD-08) |
| Database | `runs.pod_id` references `pods.id`; `runs.pod_version` stays NULL because pods are no longer versioned |
| Unknown pod id | The projector stores the run without a pod |

E-POD-01 (workflow belongs to more than one pod; pass `--pod`) stays reserved for a future `tsl.yaml` `pods` key. `pod.v2` has no workflows, so nothing raises it today.

## 6. How pods surface to each persona

```mermaid
flowchart LR
  F[pods/id/pod.yaml in repo] --> V[CI: schema and plugin tests]
  V --> S[Catalogue sync job\nSDD-08]
  S --> DB[(pods)]
  R[run.started with pod] --> DB
  DB --> API[Read API\nSDD-09]
  API --> BU[Business view:\nHome tabs, Pods,\nPod detail, one-pager]
  API --> EN[Engineer view:\nPods, Pod detail,\nactive runs, fit check]
```

### 6.1 Screens

| Screen | Business view | Engineer view |
| --- | --- | --- |
| Home | Pod tabs (`short_name`), in catalogue order: team chips, skill-library line, first 3 problems and "+ N more" | No pod block |
| Pods | Photo tiles: team avatars, name, description, role and problem counts; "Build your own pod" Phase 3 card | Cards: team chips and skill-area chips |
| Pod detail | Hero, "Who is in the pod" (first role "Leads the pod"), skill library band, numbered problems, call to action | Role grid, skill library card with "Browse skills", problems list; side column: active runs and fit check |
| One-pager | Print view of team, skill library summary and problems, labelled "Internal only" | Same |

Copy, colours and layout follow the [pod designs](../pods-change/design/index.html) and the [pods change spec](../pods-change/PODS-CHANGE-SPEC.md) §2.

### 6.2 Fit check

`pod.v2` declares no requirements, so the fit check returns no checks and the portal shows "This pod declares no requirements." The endpoint and its access checks stay, so requirements can return later without a new route.

### 6.3 Read API (for SDD-09)

| Id | Route | Access | Returns |
| --- | --- | --- | --- |
| E08 | `GET /v1/pods` | Any (class A) | Cards: `id`, `name`, `short_name`, `description`, `team`, `skill_library`, `business_problems`, `engagements`; `sort=order` (default) or `featured` (by engagements) |
| E09 | `GET /v1/pods/{pod_id}` | Any (class A) | The same fields without `engagements`; 404 for an unknown id |
| E11 | `GET /v1/pods/{pod_id}/runs` | Engineer family (class B) | Runs of the pod in the caller's systems |
| E12 | `GET /v1/pods/{pod_id}/fit?system=` | Engineer family, system grant | `{"checks": []}` |

E10 (pod metrics) and E13 (one-pager markdown) are removed: the one-pager renders from E09.

## 7. Changes

Pods are not versioned. A pod changes by a PR to `pods/<id>/pod.yaml` with CODEOWNERS approval; the catalogue sync applies it. Removing a pod folder removes the pod from the catalogue once no run references it (§8.2).

## 8. Data model (proposal for SDD-08)

### 8.1 Table

```sql
pods (
  id          text PRIMARY KEY,
  title       text NOT NULL,             -- pod.v2 name
  sort_order  int  NOT NULL DEFAULT 99,  -- pod.v2 order
  definition  jsonb NOT NULL DEFAULT '{}', -- the validated pod.yaml
  source_sha  text                       -- commit the sync read
)
```

`runs.pod_id` keeps its foreign key to `pods.id`.

### 8.2 Migration and sync

Migration `0009_pods_v2` (forward-only):

1. Stops with an error that names the run count and pod ids if any run references a removed pod, so no run loses its pod silently.
2. Drops `pod_agent_skills`, `pod_agents`, `pod_workflows` and `pod_versions`.
3. Deletes the old pod rows and drops `pods.kind`, `status`, `owner_pseudonym` and `current_version`.
4. Adds `sort_order`, `definition` and `source_sha`, and reapplies the grants.

The catalogue sync validates each `pod.yaml` against `pod.v2`, skips a pod whose id differs from its folder name, upserts the rest and deletes pods that left the repo when no run references them.

## 9. Validation rules

The schema tests (`schemas/tests`) validate every `pod.yaml` and the `pod.v2` fixtures. The plugin tests (`plugins/truminds/tests/test_structure.py`) add:

| Rule | Check | Level |
| --- | --- | --- |
| POD-V01 | Valid against `pod.v2`; `id` = folder name | Error |
| POD-V02 | The pod folder holds only `pod.yaml` | Error |
| POD-V03 | No hand-written metrics in `pod.yaml` (regex `\d+ ?%`, `\d+ PRs`) | Error |
| POD-V04 | `order` is unique across pods | Error |
| POD-V05 | Every skill area appears in the skill-library summary | Error |

## 10. Pod builder: Phase 3 preview only

The pod builder is on the DO NOT BUILD list for Release 1 (X-04, US-22).

| Item | Release 1 |
| --- | --- |
| Interactive builder | Not built |
| "Build your own pod" card on the Pods page | Static card: "Assemble roles and skills into a custom pod. Coming in Phase 3.", linking to the static builder notice |
| Builder API endpoints | None |

A Phase 3 builder would assemble team roles and skill areas into a draft `pod.yaml` that a pod owner opens as a PR; §9 applies as for any pod.

## 11. Security

| Risk | Control |
| --- | --- |
| Client names in pod text | Copy is supplied by Truminds and reviewed through CODEOWNERS; the denylist test runs on the repo |
| Invented numbers shown to clients | POD-V03 blocks numbers in pod text; pod pages show only counts from the pod file |
| Engineers seeing other teams' runs through pod pages | E11 filtered by the caller's system grants (Doc 2 §2) |
| "Talk to us" used to write into Jira or CRM | Not built: mailto or Get started only (C-08) |

## 12. Test plan

| Test | Layer | Pass condition |
| --- | --- | --- |
| Each `pod.yaml` validates | Schema tests | Pass |
| `pod.v2` fixtures | Schema tests | Valid fixtures pass; each invalid fixture fails at its expected keyword and pointer |
| POD-V01 to POD-V05 | Plugin tests | Pass for the five pods |
| Migration | Insights tests | Old pod rows and tables are gone; a run on an old pod stops the upgrade |
| Read API | Insights tests | Five pods in order for a viewer; detail fields; fit `checks == []`; runs class B; 404 for an old id |
| Screens | Portal unit and E2E | Five pods render in order; Home tabs switch by keyboard; "+ N more"; "Leads the pod"; one-pager; old id not found; axe has no serious or critical issues |

## 13. Done criteria

- `schemas/pod.v2.json` exists with valid and invalid samples; `pod.v1` is removed.
- The five pods exist as `pods/<id>/pod.yaml` and pass the schema and plugin tests.
- POD-V01 to POD-V05 are implemented.
- SDD-08 has accepted the table in §8; SDD-09 the endpoints in §6.3.
- Owners Abhishek Verma and Ekjot Singh have signed off this document.

## 14. Open items

| # | Item | Reference | Owner |
| --- | --- | --- | --- |
| O-01 | Sign off the five pods and their copy (§4) | OQ-16 | Puneet |
| O-02 | Pod ownership role: `role_grants.scope_type` has no `pod`. Proposal: CODEOWNERS on `pods/` is enough while pods are text only | new | Puneet; Gaurav Saini (DDL) |
| O-03 | The `quality-uplift`, `security-review`, `pipeline-check` and `deploy-failure` workflows were proposed for the removed Quality and Security Pod. They stay as workflows; confirm their owner in SDD-02 | new | Abhishek Verma, Ekjot Singh; Shubham Bansal (SDD-02) |
| O-05 | Doc 4 §2.0 lists the pod builder as a portal screen; X-04 forbids building it in Release 1. This document ships only a static card. Confirm | X-04 | Puneet |
| O-06 | Delivery inbox address for "Talk to us" (`VITE_PILOT_MAILTO`) | new | TBD by Puneet; SDD-09 |
| O-09 | Licence of the new hero photo (`portal/src/assets/photos/hero.jpg`) from the design handoff | new | Puneet |
| O-10 | Whether pods should link to skill ids again, so skill pages can name the pods that use them | new | Abhishek Verma, Ekjot Singh |
