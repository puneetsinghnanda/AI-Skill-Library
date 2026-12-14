# Pods change: specification

| Field | Value |
| --- | --- |
| Status | Draft for owner review |
| Owner | Gaurav Saini |
| Approver | Puneet Singh Nanda |

Version 1.0 · 14 Dec 2026 · Design owner: Gaurav Saini (frontend)
Design canvas: "Skill Library Portal — New Pods" (https://claude.ai/artifact/H1sbbAs5tZBihR6SqLi8uY)
Builds on: `docs/redesign/REDESIGN-SPEC.md` (the portal redesign). If that redesign is not merged yet, apply these changes on top of it. The tokens, components and motion rules all come from there.

What is in the handoff:
- `pods.json`: the five pods, word for word as Truminds supplied them. This is the content source of truth.
- `design/`: a clickable static prototype of every screen. Open `design/index.html`.
- `screens/`: a full-page PNG of every screen at 1440px.
- `design/img/`: the photos.

---

## 0. The rules

1. **Content changes, behaviour does not.** The pods shown in the portal change from four to five. Every function around pods keeps working exactly as today:
   - routing
   - "View pod" links
   - the one-pager print/PDF
   - the pod builder entry point
   - "Active runs of this pod"
   - Fit check
   - role and view gating
   - analytics
   - test selectors
2. **Change the data where pods are defined, not the UI.** Find the real source of pod definitions and update it there. Possible sources: API, seed data, database migration, catalogue YAML, plugin marketplace, CMS or a constants file. Components must keep rendering from data. Never hard-code a pod's copy into a component.
3. **Use the copy in `pods.json` word for word.** Do not rewrite it, add to it, or invent missing content. That includes workflows, agents, metrics, track record and "good fit when".
4. **Do not break history.** The four old pods are:
   - Brownfield Change Pod
   - Greenfield Feature Pod
   - Quality and Security Pod
   - UX Review Pod

   If anything references them by id (runs, workflows, telemetry, grants, URLs, tests), do not delete or rename those records. Hide or retire them from the catalogue in whatever way the data model already supports. Examples: a status field, a `retired`/`hidden` flag, or removal from the listing query only.
   - If the model has no such mechanism, stop and record the decision needed in the report.
   - Do not add a migration that destroys data.
5. Anything you cannot do without new backend behaviour, or that would change functionality, goes in `pods-change-report.md` instead of being built.

---

## 1. The new pods (summary; the full content is in `pods.json`)

| id | Name | Roles | Problems |
|---|---|---|---|
| `enterprise-application-modernization` | Enterprise Application Modernization Pod | 6 | 6 |
| `enterprise-ai-engineering` | Enterprise AI Engineering Pod | 7 | 6 |
| `embedding-agentic-workflow` | Embedding Agentic Workflow Pod | 7 | 6 |
| `digital-twin-workflow` | Digital Twin Workflow Pod | 8 | 6 |
| `qa-agentic-workflow` | QA Agentic Workflow Pod | 7 | 7 |

The ids are suggestions. Use the repo's existing id or slug convention.

Each pod has:
- **`name`** and **`shortName`**. The short name is the Home tab label.
- **`description`**
- **`team`**: an ordered list of human roles. The first role, "Forward Deployed Engineering (FDE) Lead", is labelled "Leads the pod".
- **`skillLibrary.summary`**: the full sentence.
- **`skillLibrary.skills`**: the sentence split into skill names, used as chips.
- **`businessProblems`**: an ordered list.
- **`design.accent`**: the colour used for the problem numbers and the card accent bar. It is presentation only, so keep it in the UI layer if the data model has no place for it.
- **`design.photo`**: the photo.

**Model change.** The old pods were described by AI agents, workflows and "people accountable". The new pods are human, forward-deployed teams with AI skills. If the data model has no fields for team roles, the skill summary and business problems:
- add them in the smallest way the existing model allows, for example optional fields, and list them in the report;
- keep the old fields so old data stays valid.

---

## 2. Screens (match `design/*.html` and `screens/*.png` exactly)

Avatar initials come from the role name:
- "FL" for the FDE Lead.
- Otherwise, the first letters of the first two words, ignoring "Engineer", "&" and "/". For example: AI Modernization Engineer → AM, QA / Validation Engineer → QV.

Avatar colours rotate through:

`#344DA1, #00798A, #3A7A1E, #B8382B, #6E4BB5, #C2410C, #22328A, #0F766E`

### 2.1 Business Home: pods section (`design/Main.html`)

- Kicker "AI PODS".
- H2 "Five teams, one for every kind of problem".
- Sub: "Forward-deployed Truminds engineers in every role, with reusable skills from the Truminds AI Skill Library built into how they work."
- **Tab bar** with five tabs labelled with `shortName`. Keep the existing tab behaviour and accessibility (`role="tab"`, `aria-selected`, keyboard).
- The dark pod card shows:
  - name and description
  - one chip per team role (avatar plus role)
  - "**Truminds AI Skill Library:**" plus the summary sentence, without the "— embedded into…" tail
  - "PROBLEMS IT SOLVES", with the first 3 problems and "+ N more" when there are more than 3
  - two buttons: "Talk to us about this pod" (existing target) and "View pod" (the pod's detail route)
  - the pod photo on the right
- Also on Home: How it works, step 2 "Pick a pod". The new text is "Choose the forward-deployed team for your problem, backed by reusable AI skills."
- If the Home tabs today show pods from data, they keep doing so. If the Home section was hard-coded, move it to the same pod data. This is not a behaviour change.

### 2.2 Business Pods list (`design/BizPods.html`)

- **Hero:**
  - kicker "Pods"
  - H1 "Forward-deployed AI engineering teams"
  - lead "Each pod is a Truminds engineering team that works inside your organisation, backed by reusable skills from the Truminds AI Skill Library."
  - CTAs "See a pod" (first pod) and "Open capability map"
  - a photo, with a floating card showing the first pod's name, its team avatars and "N roles · AI Skill Library built in"
- **Section** "Five pods" / "Pick the team for the problem". The grid holds five cards in the order of `pods.json`, then the existing "Build your own pod" card. Change its copy to "Assemble roles and skills into a custom pod. Coming in Phase 3." Its link and behaviour stay as they are.
- **Each card:**
  - photo with a 6px accent bar
  - team avatars
  - name and description
  - "Team: N roles · Solves: N business problems"
  - "View pod"
- **The old card "Draft" badge and the "First-try pass" line are removed**, because the new pods have no status or run data.
  - If the portal shows a real status or real metrics from data, keep showing them.
  - Report which case applied.
- **CTA band:** "Not sure which pod fits?" / "Start from the business problem. Each pod lists the problems it solves." with the buttons "Talk to us" and "Open capability map".

### 2.3 Business Pod detail (`design/BizPod<Key>.html`, one per pod)

Sections, top to bottom:

1. **Hero (dark):**
   - back link "All pods"
   - H1 with the pod name
   - lead with the description
   - CTAs "Talk to us about this pod" and "Download one-pager" (the existing one-pager route for this pod)
   - photo with a floating card: "The team", the avatars, and "N roles · N skill areas"
2. **"Who is in the pod":**
   - H2 "N roles, one forward-deployed team"
   - a grid of role cards: avatar tile and role name. The first card adds "Leads the pod".
3. **"Truminds AI Skill Library" (dark band):**
   - H2 "Reusable skills, built into how the team works"
   - the full summary sentence
   - skill chips with a dot in the pod's glow colour
4. **"What business problems does it solve?":**
   - H2 "Built for these problems"
   - numbered cards 01–N, with the number in the accent colour
5. **CTA band:** "Bring the {name} to your organisation" / "Tell us the problem. We will propose the team and a pilot with clear owners." with the buttons "Talk to us about this pod" and "All pods".

**Removed, because the content does not exist for the new pods:**
- the agent cards and "People accountable"
- "How the pod works" (workflow steps)
- "What the client gets"
- "Good fit when" / "Not a fit when"
- "Track record"
- the "Brownfield"/"Draft" pills

If any of these render from real data in the code today, hide them for pods without that data, so empty states never show. Do not delete the component or its data path. Report it.

### 2.4 Pod one-pager (`design/BizPodOnePager<Key>.html`)

Keep the existing print or "save as PDF" behaviour, the "Internal only" tag and the layout. Contents:

- the photo header
- the brand line
- "Pod one-pager", the name and the description
- "Who is in the pod" (bulleted roles)
- "Truminds AI Skill Library" (the summary)
- "What business problems does it solve?" (bulleted)
- footer: "Truminds Software Systems · {date}"

### 2.5 Engineer Pods list (`design/EngPods.html`)

- Title band:
  - title "Pods"
  - sub "Forward-deployed engineering teams, the roles in each, and the AI Skill Library skills they use."
- Grid of five cards (with a 4px top border in the accent colour). Each card has:
  - name and description
  - "Team · N roles" with role chips
  - "AI Skill Library" with mono skill chips
  - "View pod"
- Then the existing "Build your own pod" card, with the new copy above and the existing link.
- The old "Workflows · N skills" row is removed unless the code has real workflow data for the pod. If so, keep it and report it.

### 2.6 Engineer Pod detail (`design/EngPod<Key>.html`)

- Title band:
  - back link "All pods"
  - H1 with the name
  - sub with the description
  - no run command, because the new pods have no workflow command. If the code shows one from data, keep it.
- "Who is in the pod" with "N roles" on the right: a grid of role cards. The first card has "Leads the pod".
- Main column:
  - **"Truminds AI Skill Library" card:** the summary, the skill chips and a "Browse skills" link to the Skills route.
  - **"What business problems does it solve?" card:** a numbered list.
- Side column: **"Active runs of this pod"** and **"Fit check"**. They keep their existing data, behaviour and empty states.
  - For pods with no runs, the empty state is "None in your systems.".
  - If Fit check depends on pod fields that the new pods lack (for example a workflow id or verifier profile), keep the control and show its existing "not available" state. If there is none, hide it, and report it either way.

---

## 3. Places to update besides the pod screens

Search the codebase for every reference to the old pod names and ids, and handle each:
- copy, routes, links
- capability map
- Impact "Most-used pods"
- Get started
- Skills ("used in pods")
- pod builder presets
- tests, fixtures, mocks, storybook

Rules:
- Text that describes the catalogue changes to the new pods.
- Data that records history (runs, metrics, audit) stays as it is.
- Charts of historical usage may still show old pod names. That is correct. Note it in the report.

---

## 4. Acceptance checklist (tick in the report)

- [ ] Pod definitions updated at their real source; no pod copy hard-coded in components.
- [ ] Every string matches `pods.json` exactly, including order of roles, skills and problems.
- [ ] Old pods are retired without deleting or renaming anything referenced by runs, metrics or URLs.
- [ ] Both Home views, both Pods lists, all five detail pages in both views and all five one-pagers match the design at 1440px. They are responsive at 360/768/1024px with no page-level horizontal scroll.
- [ ] The Home tabs work by keyboard. The "View pod" and "Download one-pager" links go to the right pod.
- [ ] Print/PDF of each one-pager still works.
- [ ] Active runs, Fit check, pod builder, view switch and role gating behave exactly as before.
- [ ] Tests, lint, type-check and build pass. Tests are updated for new content and none are weakened. New tests cover:
  - the five pods rendering from data
  - tab switching
  - "+ N more"
  - first-role "Leads the pod"
  - retired pods hidden from the catalogue but still resolvable where history needs them
- [ ] `pods-change-report.md` written at the repo root.

## 5. `pods-change-report.md` template

```markdown
# Pods change report
Branch: … · Date: …

## Functionality changed or missed  ← read before merge
For each: what, where (file:line), why, impact, how to restore, decision needed. "None" only if nothing changed.

## Where pods are defined and what was changed
Source of truth, files touched, data/model changes (and why they are additive).

## Old pods
How they were retired; everything that still references them (runs, metrics, URLs, tests) and how each is handled.

## Design not implemented or different
Spec section, design, what was built, reason.

## Hidden sections and fallbacks
Which sections were hidden for lack of data (detail page, Fit check, workflows, status badges).

## Other references updated
List of copy/route/test changes outside the pod screens.

## Tests
Commands, before/after results, new tests.

## Screenshots
Before/after for Home pods section, Pods list (both views), one detail page per view, one one-pager.
```
