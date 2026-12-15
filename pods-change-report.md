# Pods change report

Branch: `pods/forward-deployed-pods` (rebuilt from `origin/main` at `f049f1b`) · Date: 2026-12-15

**Scope: portal only.** The portal shows the five forward-deployed pods. The insights service, its database, the
`pod.v1` schema and the `pods/` catalogue folders are unchanged, so the four old pods stay in the database and run
history keeps them. The first version of this branch also changed the backend (pod.v2, migration `0009_pods_v2`,
sync); that work was taken out after review and is kept on the tag `backup/pods-forward-deployed-pods-full`.

## Functionality changed or missed

Read this section before merging.

| # | What | Where | Why | Impact | Decision needed |
| --- | --- | --- | --- | --- | --- |
| 1 | The pod list is portal content, not catalogue data | `portal/src/content/pods.json`, `content/pods.ts` | Portal-only scope: the insights catalogue still has the old pods | A pod change needs a portal release, not a catalogue sync | Yes: move the pods into the catalogue later (backend change) |
| 2 | Pods, Home pod tabs, Pod detail, the one-pager and top-bar search call no pod endpoint (E08, E09, E10, E13) | `Pods.tsx`, `HomeBusiness.tsx`, `PodDetail.tsx`, `PodOnePager.tsx`, `TopBar.tsx`, `app/routes.tsx` | Those endpoints serve the old pods | The old pods never appear on those screens | No |
| 3 | Home "Ready-made pods" shows the number of content pods (5), not `summary.pods_ready` | `HomeBusiness.tsx` | `pods_ready` counts the 4 old pods | — | No |
| 4 | Active runs of a pod come from `GET /v1/runs?pod=&status=open` instead of `GET /v1/pods/{id}/runs` | `PodDetail.tsx` | E11 returns 404 for a pod the service does not know | Shows "None in your systems." until runs record a new pod id | No |
| 5 | Fit check makes no API call and always says "This pod declares no requirements." | `PodDetail.tsx` | E12 knows only the old pods; the new pods declare no requirements | — | No |
| 6 | No track record, first-try pass or engagements count on pod pages | `Pods.tsx`, `PodDetail.tsx` | The designs show none, and there is no data for the new ids | — | No |
| 7 | Skill detail no longer lists the pods that include a skill ("Included in … pod", "See the pod") | `SkillDetail.tsx` | E05 `pods` names the old pods | A skill page does not name a pod | Yes: SDD-10 O-10 |
| 8 | Home pod tabs are in content order, not "featured" | `HomeBusiness.tsx` | The design shows a fixed order | Tab order is stable | No |
| 9 | Pod run command chip (`/truminds:run <workflow>`) removed from Engineer pod detail | `PodDetail.tsx` | The new pods have no workflows | Engineers start runs from skills or workflows as before | No |

**`tsl --pod`:** the insights service does not know the five new ids. A run started with `--pod application-modernization-pod`
(or any new id) is parked as `unknown_pod` and never shows in Runs or Insights. Until the backend change adds the
pods, start runs without `--pod`.

## Where pods are defined and what was changed

- **Source:** `portal/src/content/pods.json`, the five pods copied word for word from `docs/pods-change/pods.json`, in its order. Accent colours and photos stay in `content/pods.ts`, keyed by pod id (spec §1).
- **Ids:** `application-modernization-pod`, `enterprise-ai-engineering-pod`, `embedding-agentic-workflow-pod`, `digital-twin-workflow-pod`, `qa-agentic-workflow-pod`. The `-pod` suffix matches the `run.started` pod pattern `^[a-z][a-z0-9-]{2,35}-pod$`, so the same ids can move into the catalogue later.
- **Portal API layer:** `api/schema.d.ts`, `types.ts`, `queries.ts` and the mocks match `main` (the backend contract is unchanged). `contract.test.ts` adds `status` and `pod` to the `/v1/runs` parameters the screens send; both exist in the OpenAPI.
- **Portal screens:** Home pod tabs, Pods (both views), Pod detail (both views) and the one-pager rebuilt from the designs; `theme/pods.css`, pod colour tokens with contrast pairs, `assets/photos/hero.jpg`.
- **Not changed:** `services/insights/` (no migration), `schemas/`, `pods/`, `plugins/`, `tsl`.

## Old pods

`brownfield-change-pod`, `greenfield-feature-pod`, `quality-security-pod` and `ux-review-pod` stay in the insights database and in `pods/`.

| Reference | Handling |
| --- | --- |
| Pods page, Home pod tabs, top-bar search | Not shown (content has only the five new pods); tested |
| URLs `/pods/<old-id>` and `/pods/<old-id>/one-pager` | "Pod not available"; tested |
| Runs in the database | Unchanged; they keep `pod_id` = the old id. Run screens do not show a pod |
| Business Insights "Most-used pods" | Keeps the old names (run history, spec §3); labels only, no links; tested |
| Business Insights "active pods on live engagements" | Unchanged; counts pods of runs in the period |
| Pod API endpoints (E08–E13) | Unchanged; still serve the old pods |
| Old HTML prototypes (`docs/ux/prototype/`, `docs/redesign/design/`), `docs/archive/`, `docs/redesign/after/*.png` | Left as they are: they record earlier states |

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
- Fit check: always "This pod declares no requirements." after a system is chosen (item 5).
- Workflows, agents, people accountable, status badges, kind pills, track record: not shown for the new pods.
- Active runs: "None in your systems." when empty.

## Other references updated

- SDD-09 §4.3, §4.7 (skill detail pod row), §4.9 and §4.10; `docs/pods-change/README.md`.
- Portal copy outside pod screens: How it works step 2 and the client line (`content/how-it-works.ts`); Home "Pick a pod" step; Skill detail pod blocks removed.
- Removed portal code: `WorkflowStrip`, `POD_KIND`, `podStatus`.

## Tests

Commands (in `portal/`): `npm run typecheck`, `npm run lint`, vitest on Node 20, `npm run build`, `npx playwright test`.

| Suite | After |
| --- | --- |
| Portal vitest | 393 passed |
| Portal e2e (Playwright, axe) | 49 passed |
| Portal lint, types, build | Pass |

New or changed tests in `portal/src/screens/pods.test.tsx`: both lists in content order, Home tabs with arrow/Home/End keys, "+ 3 more" and "+ 4 more", "Leads the pod", detail sections, an old id shows "Pod not available" (detail and one-pager), Active runs query `/v1/runs?pod=…&status=open` and no `/v1/pods` or `/v1/catalogue/pods` call, Home shows 5 tabs and no old pod even when the pod API fails, search finds a new pod and no old one, Business Insights still names an old pod in "Most-used pods", initials and summary helpers.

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
