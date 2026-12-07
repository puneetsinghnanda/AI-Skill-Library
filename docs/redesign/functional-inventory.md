# Portal functional inventory (before the redesign)

| Field | Value |
| --- | --- |
| Status | Draft for owner review |
| Owner | Gaurav Saini |
| Approver | Puneet Singh Nanda |

Taken on branch `redesign/portal-v2` before any UI change, from the code in `portal/` at
`313fcfe`. Every line below must still be true after the redesign. IDs (F-xx) are used by
`redesign-report.md` to mark each line same / changed / missing.

Stack: Vite 5, React 18, TypeScript strict, React Router 6 (data router, `createBrowserRouter`),
TanStack Query 5, MSAL React (Entra) or GitHub cookie sign-in, plain CSS (`src/theme/tokens.css`,
`base.css`, `print.css`), `@fontsource` fonts (self-hosted, CSP `font-src 'self'`). No CSS or UI
framework. Tests: Vitest + Testing Library + vitest-axe + MSW; Playwright + axe-core for e2e
(against `npm run demo`). Lint: ESLint (jsx-a11y strict, no hex in style props), Stylelint
(`color-no-hex` outside `tokens.css`, no `!important`), Prettier. Strict CSP: `style-src 'self'`
(no `<style>`/inline style attributes in HTML; React `style` props via CSSOM are fine),
`img-src 'self' data:`.

## Baseline (before any change)

| Command | Result |
| --- | --- |
| `npm run lint` | pass |
| `npm run typecheck` | pass |
| `npm run check:tokens` | pass (34 pairs) |
| `npm run check:api` | pass (no drift) |
| `npm test` | see `redesign-report.md` (Tests) |
| `npm run build` | see `redesign-report.md` (Tests) |
| `npm run e2e` | needs the pinned Playwright Chromium; see report |

## 1. Routes (`src/app/routes.tsx`)

| ID | Route | Business view | Engineer view | Notes |
| --- | --- | --- | --- | --- |
| F-01 | `/auth/callback` | AuthCallback | same | outside the shell |
| F-02 | `/` | HomeBusiness | HomeEngineer | chosen by `useView().view` |
| F-03 | `/how-it-works` | HowItWorks (client column) | HowItWorks (commands column) | |
| F-04 | `/skills` (`?q=`, `?role=`) | Skills, `status=pilot,production` | Skills, server default statuses | q debounced 250 ms, kept in URL (replace) |
| F-05 | `/skills/:skillId` (`?tab=io\|quality\|versions\|workflows`) | SkillDetail: Why clients care / What the client receives | SkillDetail + tabs | loader prefetches `q.skill` |
| F-06 | `/get-started` (`#help`) | Business steps | Engineer steps + dev-seat details | |
| F-07 | `/pods` | Pods (best for, first-try) | Pods (workflows, skill count) | |
| F-08 | `/pods/builder` | static Phase 3 notice | same | matched before `/pods/:podId` |
| F-09 | `/pods/:podId` | PodDetail (client gets, fit, track record) | PodDetail (active runs, fit check) | loader prefetches `q.pod` |
| F-10 | `/pods/:podId/one-pager` | PodOnePager (print) | same | |
| F-11 | `/insights` (`?period=90d\|12m\|all`) | InsightsBusiness (H1 page) | InsightsEngineering (runs tab) | |
| F-12 | `/insights/engineering/:tab` (`?project=&system=&period=90d`) | redirect to `/insights` (EngineerOnly) | InsightsEngineering | tabs runs/skills/usage/health |
| F-13 | `/insights/capability-map/share` | CapabilityMapShare (print) | same | `audience=shared` |
| F-14 | `/insights/skills/:skillId/improvement` | redirect to `/insights` | ImprovementReport | |
| F-15 | `/runs/:runId` | redirect to `/insights` (TC-POR-003) | RunDetail | |
| F-16 | `/admin`, `/admin/clients`, `/admin/projects`, `/admin/roles`, `/admin/users`, `/admin/*` | AdminOnly: non-admins get NotFound | same | |
| F-17 | `*` | NotFound ("Page not found", Go to Home) | same | |

## 2. Shell (`AppShell.tsx`, `TopBar.tsx`, `StatusBanner.tsx`)

| ID | Behaviour |
| --- | --- |
| F-20 | Skip link "Skip to main content" → `#main` (main has `tabIndex=-1`). |
| F-21 | On route change: scroll to top, focus `main h1` (retries for 30 frames, then `#main`). |
| F-22 | While `/v1/me` loads: empty top bar + page skeleton. On 403: NoAccess (with GitHub detail in github mode). On other error: "The portal could not load" + ErrorState with retry. |
| F-23 | `me.roles.length === 0` → NoAccess page only (no main nav), with Sign out. |
| F-24 | Test environment banner when `VITE_ENVIRONMENT=test` or `/v1/status.environment === 'test'` ("TEST ENVIRONMENT · Data here is for testing only…"). |
| F-25 | "Insights are behind" banner (`role=status aria-live=polite`) when `/v1/status.behind`; status polls every 60 s. |
| F-26 | Demo banner slot (`banner` prop) rendered under the top bar (demo build only). |
| F-27 | Footer: "Truminds AI Skill Library · {envName} · build {buildId}" and "Need help?" (`VITE_HELP_URL` or `/get-started#help`). Shown on every screen. |
| F-28 | Brand link to `/` with aria-label "Truminds AI Skill Library home". |
| F-29 | Main nav `nav[aria-label=Main]`: Home, How it works, Skills, Pods, Insights, Get started, Admin (Admin only if `isAdmin(me)`). Active via `aria-current=page`: skill detail → Skills; pod detail/builder → Pods; `/runs` and `/insights/*` → Insights. Exactly one active. |
| F-30 | Top-bar search (`form role=search aria-label="Site search"`, searchbox "Search skills, roles, pods"): fetches skills+pods (limit 100) on first focus; suggests ≤5 skills + ≤3 pods; live count; Esc closes; Enter → `/skills?q=…`. |
| F-31 | View switch `group "View as"` with Business/Engineer `aria-pressed` buttons; shown only when `me.can_switch_view`; choice stored in `localStorage tm.view`; default `me.default_view`; ignored when user cannot switch. |
| F-32 | User chip: avatar initials (`display_name` or pseudonym), role label (`me.role_label`), "Sign out" button: `qc.clear()` then `auth.signOut()` (MSAL logoutRedirect, or GitHub `POST /auth/logout` then `/`). |
| F-33 | No sidebar exists today (nothing to remove). |
| F-34 | Document title per screen: `{title} · Truminds AI Skill Library` (PageTitle). |

## 3. Data per screen (`src/api/queries.ts`)

Staleness: catalogue/pods 5 min; insights/runs 60 s with refetch on window focus; me 10 min;
status 60 s + `refetchInterval` 60 s; run detail polls every 60 s **only while RUNNING**. Retry:
network/5xx twice with backoff, 429 once after Retry-After, other 4xx none. Every request has
`X-Request-ID`.

| ID | Screen | Calls |
| --- | --- | --- |
| F-40 | Shell | `/v1/me`, `/v1/status`; search: `/v1/catalogue/skills?limit=100`, `/v1/catalogue/pods?limit=100` (lazy) |
| F-41 | Home Business | `/v1/catalogue/summary`, `/v1/insights/business?period=90d`, `/v1/catalogue/pods?limit=3&sort=featured` |
| F-42 | Home Engineer | `/v1/me/home?tz=`, `/v1/runs?owner=me&limit=5`, `/v1/catalogue/skills?role=&limit=3` (only if role), `/v1/catalogue/releases?limit=1` |
| F-43 | Skills | `/v1/catalogue/summary`, `/v1/catalogue/skills?q&role&status&period=90d&limit=100` |
| F-44 | Skill detail | `/v1/catalogue/skills/{id}`; Quality tab: `/quality?period=90d` (enabled only on that tab) |
| F-45 | Pods | `/v1/catalogue/pods?limit=100`; per card `/v1/pods/{id}/metrics?period=all` when card has no `metrics` (business view) |
| F-46 | Pod detail | `/v1/pods/{id}`; business: `/metrics?period=all`; engineer: `/runs?status=open`, `/fit?system=` (when a system is chosen) |
| F-47 | Pod one-pager | `/v1/pods/{id}/one-pager`, `/v1/pods/{id}` |
| F-48 | Insights Business | `/v1/insights/business?period=`, `/v1/capability-map?audience=internal` |
| F-49 | Insights Engineering | runs tab: `/v1/insights/engineering/runs`, `/v1/runs?project&system&period&include=names?&limit=25` (infinite, cursor); skills/usage/health: `/v1/insights/engineering/{tab}` |
| F-50 | Capability map share | `/v1/capability-map?audience=shared` |
| F-51 | Improvement report | `/v1/improvement/skills/{id}` |
| F-52 | Run detail | `/v1/runs/{id}` (`include=names` when Show names on) |
| F-53 | Get started | `/v1/catalogue/releases?limit=1` |
| F-54 | Admin lists | `GET /v1/admin/clients?consent`, `/projects`, `/systems`, `/role-grants?status`, `/users?active`, `/users/{p}/keys` (infinite, "Show more") |
| F-55 | Admin actions | `POST` create client, consent record/withdraw, create project, create system, grant role, revoke grant, deactivate user, revoke key — with a `Portal.Write` token requested only on submit; no retry; invalidates `['admin']` on success. |

## 4. Interactive elements per screen

### Home Engineer (F-60…)
- F-60 H1 "Welcome back"; buttons "Install the plugin" → `/get-started`, "Open GitHub repo" → `VITE_MARKETPLACE_REPO_URL`.
- F-61 Run command chip `/truminds:run <workflow> <ticket>` with copy (clipboard, "Copied" for 2 s, aria-label "Copy command: …").
- F-62 Stat tiles: My active runs; Waiting on me (amber if > 0, sub "N question(s) · N approval(s)"); First-try pass (% green, sub "my last N steps"); PRs this month. Null → "No data yet".
- F-63 "My runs" table (Run link short id + `title` full id → `/runs/:id`, Ticket, Workflow · step, Status badge, Next action) + "All runs →" `/insights`. Loading skeleton, ErrorState+retry, empty "No runs yet".
- F-64 "Skills for your role · {label}" cards (id, version, summary, first-try badge) → `/skills/:id`; "All skills →" `/skills?role=`. No role → "No agent role on your profile" empty state; no skills → "No skills for your role yet".
- F-65 Side "Waiting on me": question/approval items linking to the run, "Open open-questions.md" link; empty "Nothing is waiting on you."; note about question text.
- F-66 Side "What's new": release notes + "Plugin {version}" / "Release {tag}"; empty "No releases yet.".
- F-67 Side "My systems": system code + pack badge ("Context pack fresh · signed N days ago" / stale with days+drift); empty "You have no systems yet."; note "A stale pack caps confidence at Medium. Ask the tech lead to run `tsl context build`."

### Home Business (F-70…)
- F-70 H1 "Reusable AI skills…", "See how it works" → `/how-it-works`, "Explore pods" → `/pods`; example check card (static).
- F-71 Impact tiles from summary (skills in production, ready-made pods) and business (first-try pass, PRs delivered 90 d).
- F-72 Four building blocks (static).
- F-73 "Search skills by task" form → `/skills?q=` ; role tiles → `/skills?role=`; domains badges.
- F-74 Featured pods (≤3) → `/pods/:id`; "All pods →"; empty text.
- F-75 CTA band: "Open capability map" → `/insights`; "Request a pilot" (mailto, only when `VITE_PILOT_MAILTO`).

### Skills (F-80…)
- F-80 Search input (max 60, debounced 250 ms → `?q`), role filter chips (`group "Filter by role"`, aria-pressed → `?role`), live count "N skills · …", cards → `/skills/:id`; engineer: "View source on GitHub"; empty "No skills match".
- F-81 Business cards show phase + "Output: …"; engineer cards show id+version and first-try badge.

### Skill detail (F-85…)
- F-85 Back "← All skills"; badges role/phase/status; H1 title; summary.
- F-86 Engineer: "Use it in Claude Code" chip (run command), "SKILL.md on GitHub", "Install plugin" → `/get-started`; tabs (tablist "Skill details", arrow/Home/End keys, `?tab=` replace) with I/O, Quality (HBars, "Open improvement report →" only if `canOpenImprovement`), Versions table, Used in workflows.
- F-87 Business: "Offer it to a client" card, "See the pod" → first pod, "Download one-pager" = `window.print()`, "Request a pilot" (mailto if configured); Why clients care / What the client receives (or "The skill owner has not written this yet.").
- F-88 Four stat tiles (runs 90 d, first-try, high confidence, signed eval pass rate).

### Pods / Pod detail / one-pager / builder (F-90…)
- F-90 Pods: cards (title, status, summary, agents, engineer workflows+skill count / business best-for + first-try), "View pod" → detail; persona strips; "Build your own pod" card → `/pods/builder`; empty state.
- F-91 Pod detail: back "← All pods"; engineer run-command chip; business "Download one-pager" → `/pods/:id/one-pager`, "Request a pilot" (mailto if configured); Who is in the pod; People accountable; workflow strip (ids only in engineer view); engineer: Active runs table + Fit check select (`combobox "System"`); business: What the client gets / Good fit / Not a fit / Track record.
- F-92 One-pager: "← Back to the pod", "Print or save as PDF" (`window.print()`), internal-only badge, SafeMarkdown text, track record.
- F-93 Builder: static Phase 3 notice, "← All pods", "Back to pods". No inputs, no API call.

### Insights (F-100…)
- F-100 Business: H1 "Impact and capability"; Period select (`?period`); "Share capability map" → share page; 5 tiles; PRs per month bar chart (with table view); most-used pods HBars; capability map table (internal); empty texts.
- F-101 Share page: "← Insights", Print button, 5 tiles, shared map (no pilot skills).
- F-102 Engineering: H1 "Monitoring"; Project / System / Period selects (URL params, replace; project change clears system; systems limited to the caller's scope from `/v1/me`); tabs (tablist "Monitoring views", navigates to `/insights/engineering/:tab` keeping query); "Show names (each reveal is recorded)" only when `me.can_reveal_names` and on the Runs tab; off by default, not remembered; sends `include=names` (server audits).
- F-103 Runs tab: 6 tiles (Running, Paused for input + oldest wait, Waiting for approval, Completed, Cancelled, Aborted + codes), Step outcomes bar (role=img, legend), Runs table (9 columns), "Load more runs" (disabled while fetching; "Loading more runs…"), empty "No runs in this view".
- F-104 Skill performance table (9 columns; open flags link to improvement report when allowed), legend note.
- F-105 Usage: 5 tiles, Runs by workflow bars, RD-1 note, weekly table, cost table.
- F-106 Health: context packs list, CI verification kv, telemetry kv (or "Shown to tech leads…").
- F-107 Footer note "Views refresh every 5 minutes. Times are in your local time."; empty scope "No systems in your scope yet".
- F-108 Improvement report: back "← Skill performance", tiles, flags/signals/clusters/version/improvements tables, run links.

### Run detail (F-110…)
- F-110 Back "← Monitoring" → `/insights`; H1 run id (mono); live "Running" indicator or status badge; meta line (ticket · workflow version · system · engineer · context pack …); "Some events have not arrived yet" badge when `is_partial`.
- F-111 Copy run id (CodeChip with copy), "Companion repo" link (`links.companion_runs_url`).
- F-112 Progress card: "N of M steps done · step k running · …" (aria-live), progress track `role=img` aria-label "Progress: …", step list "Steps of this run" with `aria-current=step`; "Pause motion"/"Play motion" toggle and "Live" while RUNNING.
- F-113 Now card: eyebrow Now running / Paused / Run ended + step position, title ("Claude is working on {step}", "{status} at {step}"), facts (skill, attempt, laptop note), indeterminate bar when live, "Next action" text ("None needed. Claude is working." when live and none) + command chip.
- F-114 Step details table (#, Step, Skill+version, Outcome, Confidence, Attempts, AI time [only when measured], Record). "View" button (`aria-pressed`, sr "check record for {step}") selects the step for the record panel. Default selection = newest step with a record.
- F-115 Check record panel (side): "Check record · {step}"; decided by / signed key / status word; S1–S6 signals kv; hard gates passed/failed; caps; findings blocker/major/minor; reasons; findings dropped; CI re-check; per-step metrics (AI time, engineer wait, model calls, tokens, cache read, notes). Empty texts.
- F-116 Approvals table (when any).
- F-117 Pull requests card (repo #n link, PR state badge, CI badge; empty texts), Tokens and cost card, Run metrics card (when `step_metrics`).
- F-118 Activity card: newest first, live item on top, first 8 then "Show all N"/"Show fewer" (`aria-expanded`).
- F-119 Open questions cards (badge, asked at, age, evidence, "Read and answer in open-questions.md"); empty "No questions in this run.".
- F-120 "Show names (each reveal is recorded)" checkbox when `me.can_reveal_names`; refetches with `include=names`.
- F-121 Loading skeleton; error "Run not available" + ErrorState (404 text, code, request id); "No steps yet" empty state.

### Get started / How it works (F-130…)
- F-130 Get started: repo card (URL, plugin version/tag, "Open on GitHub"); engineer steps with copy chips (plugin version from releases); "Development seats only" `<details>`; Before you start; Need help? (`#help`). Business: 4 step cards with links.
- F-131 How it works: static flow strip, 7 steps (engineer: commands with copy; business: client text), outcomes, where things live.

### Admin (F-140…)
- F-140 AdminPage: H1, sub, `nav "Admin sections"` (Overview, Clients and consent, Projects and systems, Role grants, Users and keys; `aria-current`), audit note.
- F-141 Overview: 4 link cards, "Before you start" list. No API.
- F-142 Create client: code (`CL-…`), display name (≤200), aliases (≤20); messages: "Enter a client code. CL- and 2 to 8 …", "Enter the client’s display name (up to 200 characters).", "Up to 20 aliases."; focus first error; result "Client X created. Deny-list version N." + "Recorded in the audit log.".
- F-143 Record consent: code, reference (`^[A-Z0-9-]{3,40}$`), scope checkboxes (≥1). Withdraw consent: code → ConfirmDialog "Withdraw consent for {code}?" → POST withdraw.
- F-144 Create project (client code, project code). Create system (project, system code, domain, companion repo, repeatable product repos with add/remove, ≤20).
- F-145 Grant role: pseudonym (not yourself: "You cannot grant a role to yourself."), role, applies-to, stage/scope; result with grant id. Revoke grant form: grant id + reason → confirm.
- F-146 Deactivate user: pseudonym (not self) + reason → confirm "Deactivate {p}?". Revoke key: key id, reason select, compromised-since (for some reasons), note → confirm "Revoke key {id}?".
- F-147 Lists: Clients (consent filter), Projects, Systems, All role grants (status filter, row "Revoke" → confirm with Reason field), Users (show filter, "Keys" → keys panel with row revoke + reason; "Deactivate" → confirm with reason). "Show more" paging. ActionError mapping incl. E-ADM-01 "You cannot grant a role to yourself. Ask another admin.".
- F-148 ConfirmDialog: `role=alertdialog aria-modal`, focus starts on Cancel, Tab trapped, Esc cancels, focus returns to opener; confirm button disabled + "Working…" while busy. Submit buttons disabled + "Saving…" while pending.

## 5. Role and permission gating
- F-150 Admin nav + `/admin/*` only for `isAdmin(me)` (Entra app role Admin); others NotFound.
- F-151 Names reveal only for `me.can_reveal_names` (RD-1 roles), per request, audited by the server.
- F-152 Business view never shows run ids, tickets, systems, projects, clients, pseudonyms or names (TC-POR-002 test patterns); engineer-only routes redirect to `/insights`.
- F-153 Improvement report links only when `canOpenImprovement` (eng lead, admin, skill owner of that skill).
- F-154 View switch only when `can_switch_view`.

## 6. Loading, empty and error states
- F-160 `Section`: skeleton while pending; ErrorState (plain words per status, error code, request id, "Try again") on error; page continues to render other sections.
- F-161 StatTile null → "No data yet" / "Not enough data".
- F-162 Status words always text + icon (TC-POR-007).

## 7. Auth
- F-170 Entra: auth code + PKCE redirect, tokens in memory, silent retry on 401, write scope on admin submit. GitHub mode: cookie, `/auth/github/login` on 401, `X-Requested-With` on writes, sign-out `POST /auth/logout`.
- F-171 Roles source: `/v1/me` (`roles`, `role_label`, `app_roles`, `display_name`, `pseudonym`).

## 8. Telemetry, selectors, aria, keys
- F-180 No analytics events and no `data-testid` in app code. Tests select by role/name/text (see `src/**/*.test.tsx`, `e2e/*.spec.ts`).
- F-181 Keyboard: tabs arrow/Home/End; search Esc; dialogs Esc + focus trap; skip link.
- F-182 Tables in focusable labelled regions (`role=region`, `tabIndex=0`, caption).
- F-183 Print styles (`print.css`, `.no-print`) for one-pagers and share map.
