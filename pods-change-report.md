# Pods change report

Branch: `pods/forward-deployed-pods` (from `origin/main` at `5336768`) · Date: 2026-12-14

## Functionality changed or missed

Read this section before merging. Every item below is intended, and each one follows from the new pod data having no field for it.

| # | What | Where | Why | Impact | How to restore | Decision needed |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Pod metrics endpoint E10 `GET /v1/pods/{id}/metrics` removed, and with it the "Track record" and "First-try pass" blocks | `services/insights/app/api/v1/read/pods.py`; `portal/src/screens/PodDetail.tsx`, `Pods.tsx` | The new designs show no metrics; `pod.v2` has no status or workflows to measure | Pod pages show no run numbers. Runs can still carry a pod (`runs.pod_id`), and "Most-used pods" on Insights still works | Add the route back, computed from `mv_skill_daily` by `pod_id` (the view still groups by pod) | No |
| 2 | One-pager endpoint E13 `GET /v1/pods/{id}/one-pager` and `one-pager.md` files removed | `pods.py`; `portal/src/screens/PodOnePager.tsx` | The one-pager now renders from the pod data (spec §2.4) | The one-pager has no free text beyond the pod fields | Add an optional text field to `pod.v2` | No |
| 3 | Skills no longer link to pods: "Included in … pod", "See the pod" and the E05 `pods` key are gone | `portal/src/screens/SkillDetail.tsx:236`; `services/insights/app/api/v1/read/catalogue.py` | `pod.v2` skill areas are display text, not skill ids | A skill page cannot say which pod uses it. It now says "Run by the <role> agent." | Add skill ids to `pod.v2` | Yes: SDD-10 O-10 |
| 4 | Draft and pilot gating of pods removed; Business users see all pods | `pods.py` (no `_visible`); migration drops `pods.status` | Your decision: all five pods are visible to everyone | No pod can be hidden from Business users | Add a status field back | No |
| 5 | Home pod tabs are in catalogue order (`order` 1–5), not "featured" (by engagements) | `portal/src/screens/HomeBusiness.tsx:286` | The design shows the five pods in a fixed order; featured order would move tabs as usage changes | Tab order is stable | Pass `sort: 'featured'` (the API still supports it) | No |
| 6 | Top-bar search over pods matches name, description, team and skill areas, not title, summary and agents | `portal/src/app/TopBar.tsx:66` | Old fields are gone | Search finds pods by role ("Performance Engineer") or skill area | — | No |
| 7 | "Active runs of this pod" empty text is now "None in your systems." | `portal/src/screens/PodDetail.tsx:75` | Spec §2.6 | Copy only | — | No |
| 8 | The fit check always returns no checks, so the portal shows "This pod declares no requirements." | `pods.py:154`; `PodDetail.tsx:48` | `pod.v2` has no `best_fit.requires` | The check has nothing to check, but the route and its access control stay | Add requirements to `pod.v2` | No |
| 9 | Pod migration is forward-only and stops if any run still references a removed pod | `services/insights/alembic/versions/0009_pods_v2.py:36`, `:66` | You said no pod run has ever happened. I checked that in the code, not in the live database, so the migration refuses to drop links rather than doing it silently | If the onrender database has such a run, the deploy fails with the count and pod ids, and nothing changes | Decide what to do with those runs, then rerun the migration | Only if it fires |
| 10 | Pod run command chip (`/truminds:run <workflow>`) removed from Engineer pod detail | `PodDetail.tsx` | Pods have no workflows | Engineers start runs from skills or workflows as before | — | No |
| 11 | RP-V06 (pod agents vs role packs) retired; `role-pack.v1` no longer mentions pods | `plugins/truminds/tests/test_role_packs.py`; `schemas/role-pack.v1.json`; SDD-01 | Pods have no agents | None | — | No |

`tsl` is unchanged. `--pod` on `tsl state start` still records any id that matches the pattern, and E-POD-01 stays reserved (SDD-10 §5).

## Where pods are defined and what was changed

- **Source of truth:** `pods/<id>/pod.yaml`, one file per pod, copied word for word from `docs/pods-change/pods.json`. Schema: `schemas/pod.v2.json`. Accent colours and photos live in the portal (`portal/src/content/pods.ts`), keyed by pod id (spec §1).
- **Ids:** `application-modernization-pod`, `enterprise-ai-engineering-pod`, `embedding-agentic-workflow-pod`, `digital-twin-workflow-pod`, `qa-agentic-workflow-pod`. The `-pod` suffix keeps the `run.started` and `run-state` pattern `^[a-z][a-z0-9-]{2,35}-pod$` unchanged. `enterprise-application-modernization-pod` is longer than that pattern allows.
- **Schema:** `pod.v1` and its fixtures deleted; `pod.v2` added with 2 valid and 11 invalid fixtures; `schemas/index.json`, `schemas/README.md` and registry §6 updated.
- **Database:** migration `0009_pods_v2` drops `pod_versions`, `pod_agents`, `pod_agent_skills` and `pod_workflows`, deletes the old rows, drops `pods.kind`, `status`, `owner_pseudonym` and `current_version`, and adds `sort_order`, `definition` and `source_sha`. This is not additive: you asked to remove the old model. `runs.pod_id` and its foreign key stay.
- **Sync:** `app/catalogue/sync.py` validates against `pod.v2`, upserts and deletes pods that left the repo when no run references them.
- **API:** E08 and E09 return `id`, `name`, `short_name`, `description`, `team`, `skill_library`, `business_problems` (E08 adds `engagements`). E11 unchanged. E12 returns `checks: []`. `openapi.json` and `portal/src/api/schema.d.ts` regenerated.
- **Portal:** Home pod tabs, Pods (both views), Pod detail (both views) and the one-pager rebuilt from the designs; new `content/pods.ts`, `theme/pods.css`, pod colour tokens with contrast pairs, and `assets/photos/hero.jpg`.

## Old pods

`brownfield-change-pod`, `greenfield-feature-pod`, `quality-security-pod` and `ux-review-pod` were deleted with their folders, one-pagers and changelogs.

| Reference | Handling |
| --- | --- |
| Runs in the database | The migration stops if any run references them (item 9) |
| Metrics (Most-used pods, Active pods) | Computed from `runs.pod_id`; with no old runs they show only new pods |
| URLs `/pods/<old-id>` | Return the "Pod not available" state (API 404, `E-API-04`); tested |
| Local seed data (`seed/generate.py`) | Uses `application-modernization-pod` |
| Tests and mocks | All moved to the new ids; `test_read_api.py` keeps `OLD_POD_IDS` to assert they are gone |
| Event fixtures (`run.started.v1`) | Example pod id changed to `application-modernization-pod` |
| `quality-uplift` and the other three proposed workflows | Kept as workflows (your decision); comments now say they were written for the removed pod |
| Old HTML prototypes (`docs/ux/prototype/`, `docs/redesign/design/`), `docs/archive/`, `docs/redesign/functional-inventory.md`, `docs/redesign/after/*.png` | Left as they are: they record earlier states |

## Design not implemented or different

| Spec section / design | What was built | Reason |
| --- | --- | --- |
| §2.2 `BizPods.html`, "Build your own pod" card | Same card, with a "Preview the builder" link and the Phase 3 badge beside the title | The `/pods/builder` route stays; the design's card has no link |
| §2.3 `BizPod*.html` | Matches, except the decorative leaf shapes around the hero photo and the star field | The portal's `MkHero` has its own background; adding them would change every hero |
| §2.6 `EngPod*.html` | Matches; role and problem grids stop at 3 columns | — |
| Hero photo | `hero.jpg` copied from the handoff; the other photos already existed byte for byte | Licence of `hero.jpg` is unconfirmed (SDD-10 O-09) |
| Top bar in the designs ("Test" badge, Admin, view switch) | Unchanged portal shell | Out of scope |

## Hidden sections and fallbacks

- Detail page sections hide when their list is empty (team, skill library, problems). All five pods have every section.
- Fit check: always "This pod declares no requirements." after a system is chosen (item 8).
- Workflows, agents, people accountable, status badges, kind pills, track record: removed, not hidden.
- Active runs: "None in your systems." when empty.

## Other references updated

- SDD-10 rewritten (control table, §13 and §14 kept). SDD-08, SDD-09, SDD-01, registry, PLN-01 (and `backlog.csv` regenerated), traceability, Doc 4 §2.0.3, TST-02, `training/business.md`, `REDESIGN-SPEC.md` (pod rows marked superseded), `README.md`, `plugins/truminds/README.md`, `deploy/render/README.md` ("5 pods").
- Portal copy outside pod screens: How it works step 2 and the client line (`content/how-it-works.ts`); Home "Pick a pod" step; Skill detail pod blocks removed.
- Removed portal code: `WorkflowStrip`, `POD_KIND`, `podStatus`, metrics and one-pager queries and mocks.

## Tests

Commands: schemas `uv run --locked --python 3.12 pytest` in `schemas/`; plugin the same in `plugins/truminds/tests`; insights pytest against a throwaway `postgres:16` container; portal `npm run lint`, `npx tsc`, `check:api`, `check:tokens`, vitest on Node 20, `npm run build`, `npx playwright test`; docs `check_links`, `check_registry`, `check_docs`, `build_backlog --check`.

| Suite | Before (on `main`) | After |
| --- | --- | --- |
| Schemas | Pass | 1187 passed |
| Plugin | Pass | 5515 passed, 7 skipped |
| Insights | 243 passed, 1 skipped | 245 passed, 1 skipped |
| Deploy and ops | — | 29 passed, 4 skipped |
| Portal vitest | 382 passed | 384 passed |
| Portal e2e (Playwright, axe) | — | 49 passed |
| Portal lint, types, `check:api`, `check:tokens`, build | Pass (68 token pairs) | Pass (94 token pairs) |
| Docs checks | Pass (105 backlog rows) | Pass (0 findings; 105 rows) |

New tests: `tests/test_pods_migration.py` (old rows and tables gone; a run on an old pod stops the upgrade); rewritten `test_pods_routes` (5 pods in order for a viewer, fields, fit `checks == []`, runs class B, 404 for old ids); POD-V01 to V05 in `test_structure.py`; `portal/src/screens/pods.test.tsx` (both lists in order, Home tabs with arrow/Home/End keys, "+ 3 more" and "+ 4 more", "Leads the pod", detail sections, one-pager, fit empty state, old id not found, initials and summary helpers). No page scrolls sideways at 360, 768, 1024 or 1440 px.

## Screenshots

At 1440 px from the demo build. Before: the old pods, from the redesign. After: `docs/pods-change/after/`.

| Screen | Before | After |
| --- | --- | --- |
| Home pods section | [viewer_-1440.png](docs/redesign/after/viewer_-1440.png) | [Main.png](docs/pods-change/after/Main.png) |
| Pods, Business | [viewer_pods-1440.png](docs/redesign/after/viewer_pods-1440.png) | [BizPods.png](docs/pods-change/after/BizPods.png) |
| Pods, Engineer | [engineer_pods-1440.png](docs/redesign/after/engineer_pods-1440.png) | [EngPods.png](docs/pods-change/after/EngPods.png) |
| Pod detail, Business | [viewer_pods_brownfield-change-pod-1440.png](docs/redesign/after/viewer_pods_brownfield-change-pod-1440.png) | [BizPodQA.png](docs/pods-change/after/BizPodQA.png), [BizPodDigitalTwin.png](docs/pods-change/after/BizPodDigitalTwin.png) |
| Pod detail, Engineer | [engineer_pods_brownfield-change-pod-1440.png](docs/redesign/after/engineer_pods_brownfield-change-pod-1440.png) | [EngPodQA.png](docs/pods-change/after/EngPodQA.png), [EngPodModernization.png](docs/pods-change/after/EngPodModernization.png) |
| One-pager | [viewer_pods_brownfield-change-pod_one-pager-1440.png](docs/redesign/after/viewer_pods_brownfield-change-pod_one-pager-1440.png) | [BizPodOnePagerQA.png](docs/pods-change/after/BizPodOnePagerQA.png) |
