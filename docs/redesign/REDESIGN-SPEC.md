# Truminds AI Skill Library portal: redesign specification

| Field | Value |
| --- | --- |
| Status | Draft for owner review |
| Owner | Gaurav Saini |
| Approver | Puneet Singh Nanda |

Version 1.0 · 2 Dec 2026 · Design owner: Gaurav Saini (frontend)
Design source: Claude Design canvas "Skill Library Portal — Redesign" (https://claude.ai/artifact/QcJtm9Y6db4RfhRCUvgA1m)
Live test portal the redesign applies to: https://truminds-skills-test.onrender.com/

This file is the single source of truth for the visual redesign. The `design/` folder next to it is a clickable static prototype of every screen. Open `design/index.html` in a browser. `screens/` holds a full-page PNG of every screen at 1440 px wide.

Contents:
- Section 0: the one rule
- Section 1: what changes and what does not
- Section 2: design tokens
- Section 3: shared shell (top bar, account popover, view switch, footer)
- Section 4: components
- Section 5: motion rules
- Section 6: Business view, screen by screen
- Section 7: Engineer view, screen by screen
- Section 8: admin screens and states (both views)
- Section 9: responsive rules
- Section 10: accessibility rules
- Section 11: content and data rules
- Section 12: screen ↔ route ↔ file map
- Section 13: acceptance checklist
- Section 14: redesign-report.md template

---

## 0. The one rule

**This is a visual redesign. No functionality changes.** Every route, API call, permission check, role gate, form field, validation rule, error message trigger, confirmation step, query parameter, loading state, empty state, polling interval, analytics event, test id and keyboard behaviour that exists today must still exist and behave the same way afterwards.

The design must give way to functionality, never the other way round:

- If the design shows something the code cannot do today, do not build new backend or API behaviour. Build only the presentation that the existing data supports. Record the gap in `redesign-report.md`.
- If a screen does something the design does not show, keep the behaviour and style it with these tokens. Record it in the report.
- Example: a filter, a column, an extra button or a state.

---

## 1. What changes and what does not

| Area | Changes | Does not change |
|---|---|---|
| Visual system | Colours, type, spacing, radii, shadows, iconography, layout | Information hierarchy only where noted per screen |
| Navigation | Top bar replaces any sidebar; sidebar removed everywhere | Route paths, link targets, active-route logic |
| Business view | Becomes a client-facing marketing-style site (dark hero bands, photos, scroll-in animation) | Data shown, view-switch mechanism, access rules |
| Engineer view | Dark top bar and title band, light dense content, cyan primary buttons, live-status motion only | Tables' columns and sorting/filtering behaviour, run data, polling |
| Run detail | Compact single-row run progress; check record opens in a dialog from "View"; Activity list scrolls after 3 items | The data on the check record, what "View" selects |
| Account | Avatar opens a popover (name, roles, sign out). There is no profile screen. | Sign-out flow, role source |
| Admin | Restyled; destructive actions keep their confirm dialogs | Every form, field, validation, confirm and audit behaviour |

---

## 2. Design tokens

Put these in one place: CSS custom properties, or the theme the repo already uses. Every value in the designs comes from this list.

### 2.1 Colour

Brand (Truminds palette):

| Token | Hex | Use |
|---|---|---|
| `--tm-navy` | `#22328A` | Brand navy, active nav underline on light, links hover, admin sub-nav active |
| `--tm-blue` | `#344DA1` | Logo blue, links, "Pass with findings" step colour |
| `--tm-green` | `#78C249` | Logo green, accents on dark |
| `--tm-coral` | `#F25A4C` | Logo coral, accents on dark |
| `--tm-cyan` | `#03B2CB` | Primary action (buttons and CTAs), live status, focus glow on dark |
| `--tm-dark` | `#060B1A` | Dark bands, hero, footer, title band |
| `--tm-topbar-dark` | `#0B1020` | Top bar background (dark theme) |

Neutrals:

| Token | Hex | Use |
|---|---|---|
| `--tm-ink` | `#141B34` | Body text, headings on light |
| `--tm-muted` | `#4A5470` | Secondary text, table headers |
| `--tm-line` | `#E2E6EE` | Card borders, dividers |
| `--tm-soft` | `#EEF1F5` | Row dividers, neutral pill background |
| `--tm-subtle` | `#F7F9FC` | Table header row, inset panels |
| `--tm-code` | `#F2F4F8` | Code block background |
| `--tm-page` | `#F5F7FA` | Engineer page background |
| `--tm-border-strong` | `#C9D0DE` | Secondary button border, dashed empty-state border |

Status tones (each pill is background and text):

| Tone | Background | Text | Used for |
|---|---|---|---|
| green | `#EDF7E6` | `#3A7A1E` | Completed, Passed, High, Active, Recorded, CI passed |
| blue | `#E8ECF8` | `#22328A` | Pass with findings, Open, Medium |
| amber | `#FBF1DC` | `#6B4600` | Paused, Low, Context pack missing, "Test" environment badge |
| grey | `#EEF1F5` | `#4A5470` | Cancelled, No record, Revoked, Inactive |
| coral | `#FDECEA` | `#B8382B` | Aborted, errors, danger |
| cyan | `#E3F5F8` | `#00798A` | Running (with live dot) |

Danger: text `#B8382B`, danger button border `#E7B7B1`, error input border 2px `#B8382B`.

Top bar (dark theme): background `#0B1020`, border `#26304F`, text `#EEF1F8`, muted `#A9B2C8`, active and accent `#8FB3FF`, search and segment background `#18203B`, active segment background `#26304F`.

Text on dark bands: headings `#FFFFFF`, body `rgb(255 255 255 / 76%)`, back links and kickers `#7FDDE6`.

### 2.2 Typography

| Role | Font | Weight | Size / line height |
|---|---|---|---|
| Marketing H1 | Montserrat | 800 | 54–64px / 1.04, letter-spacing −1.5px |
| Marketing H2 | Montserrat | 800 | 38px / 1.08, letter-spacing −1px |
| App H1 (page title) | Montserrat | 700 (Home greeting 800) | 30px / 1.2 (run id 24px in JetBrains Mono) |
| Card title H2 | Montserrat | 700 | 16–18px |
| Body (app) | Inter | 400 | 15px / 1.5 |
| Body (marketing) | Inter | 400 | 16px / 1.55; lead 19px |
| Small / meta | Inter | 400–600 | 12–13px |
| Kicker (marketing) | Inter | 700 | 14px, uppercase, letter-spacing 1.2px |
| Numbers (stat cards) | Montserrat | 700 (app 28–32px), 800 (marketing 56–72px) | |
| Code, ids, versions, system codes | JetBrains Mono | 500 | 13px |

Load the fonts with `display=swap`: Montserrat 600/700/800, Inter 400/500/600, JetBrains Mono 500. Use self-hosting or a link, whichever the repo already does.

### 2.3 Spacing, radius, elevation

- Spacing scale (px): 4, 6, 8, 10, 12, 14, 16, 20, 24, 28, 32, 40, 48, 56, 64, 88.
- App content max width: 1200px (Engineer Home 1240px). Horizontal padding 40px. Top padding 36px. Bottom padding 64px. Gap between page sections 24–28px.
- Marketing section padding: 88px 40px (hero 96px 40px 112px). Inner max width 1200px.
- Radius:
  - 8px: buttons, inputs, code blocks
  - 10px: segment, inset panels
  - 12px: popover, result banners
  - 14px: cards, tables, CTA buttons
  - 16px: dialogs
  - 24–36px: marketing cards and the CTA band
  - 999px: pills
- Shadows:
  - popover: `0 12px 32px rgb(20 27 52 / 16%)`
  - dialog: `0 24px 56px rgb(6 11 26 / 28%)`
  - marketing primary CTA: `0 10px 30px rgb(3 178 203 / 35%)`
  - card hover lift: `0 16px 32px rgb(34 50 138 / 12%)`
- Minimum interactive size: 44 × 44px. The segment buttons in the top bar are 36px tall inside a 42px group, which is acceptable.

---

## 3. Shared shell

### 3.1 Top bar (every screen, both views)

The top bar is fixed to the top of the viewport (`position: sticky; top: 0; z-index: 30`) and never scrolls away. It is 64px tall, with padding 10px 28px. Ancestors must use `overflow-x: clip`, not `hidden`, or the sticky behaviour breaks.

Left to right:

1. **Brand link to Home.** The Truminds mark (3-petal SVG, 24px; paths are in `design/*.html`), then "truminds" (Montserrat 700, 17px, white on dark), then a 1px × 20px divider, then "AI Skill Library" (14px, 600), then the environment badge "Test" (amber pill, 11px). Show the badge only where the app shows its environment today.
2. **Main nav:** Home · How it works · Skills · Pods · Insights · Get started · Admin.
   - Each item is 44px tall and 14px. Inactive items are muted.
   - The active item is accent `#8FB3FF`, weight 600, with a 2px inset underline.
   - Keep today's visibility rules. For example, Admin shows only for admins if that is the rule now.
   - The Engineer label for Insights stays whatever the route already uses. The Business page title is "Impact" and the Engineer page title is "Monitoring".
3. **Search:** a 180px field, 40px tall, with a magnifier icon and placeholder "Search". **Only render it if the portal has a working search today.** If it does not, omit it and list it in the report.
4. **View switch "View as":** a segmented control with Business and Engineer, using `aria-pressed`. It uses the existing view-switch mechanism unchanged, including persistence, the default per role and which roles can see which view.
5. **Account avatar:** a 34px navy circle with initials, inside a 44px button. It opens the account popover (3.2).

The top bar uses the dark theme on every screen in both views.

### 3.2 Account popover (replaces any profile screen)

The trigger has `aria-haspopup="true"` and `aria-expanded`. The panel is 280px wide, padding 16px, radius 12px, white, with a 1px `--tm-line` border and the popover shadow. It is anchored 8px below the avatar, right-aligned.

Contents:
- A 40px avatar and the user's full name (15px, 600).
- "Roles" (12px, 600, muted), then the user's roles as neutral pills. Use the real roles from the session, exactly as the app knows them.
- A "Sign out" button: full width, 44px, secondary style, with an exit icon. It calls the existing sign-out flow.

It closes on Esc, on an outside click and on route change. Focus moves into the panel on open and back to the avatar on close. Do not create a profile page.

### 3.3 Business title band and Engineer title band

On Business admin screens and **every Engineer screen**, the first block of the page sits on a full-bleed dark band:
- Background `--tm-dark` with two soft radial glows: blue `#344DA1` at the top-left and cyan `#03B2CB` at the top-right, both blurred.
- The page title block is the first child of `<main>`: back link, H1, sub-text, action buttons.
- The band starts directly under the top bar and ends about 26px below the title block. Content cards then start on the light page.
- On the band: H1 is white, sub-text is 76% white, the back link is `#7FDDE6`, and secondary buttons stay white.

Implement this as one reusable `PageHeader`/`TitleBand` component, not per page.

### 3.4 Footer

The footer is used on Business marketing pages only. Background `#060B1A`, with a 1px `#141C38` top border and padding 48px 40px.

Contents:
- Mark, "truminds" and "AI Skill Library"
- Footer nav: How it works · Skills · Pods · Impact · Get started
- "© Truminds Software Systems"

---

## 4. Components

Build or restyle these once and reuse them. The exact inline styles are in the `design/` HTML. When in doubt, copy the values from there.

- **Button:**
  - Primary (app): cyan `#03B2CB`, text `#06101F`.
  - Secondary: white, navy text, `#C9D0DE` border.
  - Danger: white, `#B8382B` text, `#E7B7B1` border.
  - Sizing: 44px min height, padding 0 18px, radius 8px, 14px/600.
  - Marketing CTA: 54px, radius 14px, 16px. Primary is cyan with a glow shadow and a right arrow. The secondary on dark is translucent white (`rgb(255 255 255 / 6%)`) with a 30% white border.
  - Every button keeps its current handler, disabled logic, loading state, type (submit/button) and aria label.
- **Pill / Badge:** 12px/600, padding 3px 10px, radius 999px, tones from 2.1. The **Running** pill has a pulsing live dot (Section 5).
- **Card:** white, 1px `--tm-line` border, radius 14px, padding 20–22px.
- **Stat card (app):** label 13px muted, then a number in Montserrat 28–32px, then an optional sub-line 13px muted. Tone colour for the number is optional (green or coral).
- **Table card:**
  - Card header: title 17px and an optional right-side control.
  - Header row: background `#F7F9FC`, 12px muted, 600, no wrap.
  - Body: 14px. Row divider 1px `#EEF1F5`. Row hover `#F7F9FC`. Cells padded 12px (20px on the first column).
  - The table sits in a horizontally scrollable region with `role="region"`, an aria-label and `tabindex="0"`.
  - Ids, codes and versions use JetBrains Mono 13px.
  - Keep sorting, pagination ("Load more"), filters and row links exactly as they are today.
- **Code block:** `#F2F4F8`, radius 8px, mono 13px, with a 44 × 40px copy-icon button. Keep the existing copy behaviour. If none exists, the button may be decorative only if the report notes it.
- **Tabs:** 44px tall, 14px. Active is navy, 600, with a 2px inset underline. Bottom border `--tm-line`. Keep today's tab routing or state.
- **Admin sub-nav:** pill links, 40px tall. Active is navy with white text. Inactive is white with a border.
- **Form field:** label 14px/600, hint 13px muted, input 44px tall with radius 8px.
  - Error state: 2px `#B8382B` border, `aria-invalid="true"` and a message with an error icon below the input. Use the existing validation text.
- **Result banner:** `role="status"`, radius 12px, tone background, icon, title 15px/600 and detail 14px. Use it for success after create/grant and for errors.
- **Dialog (confirm):**
  - Overlay `rgb(6 11 26 / 45%)`, fixed below the top bar.
  - Panel 520px wide, radius 14px, padding 24px, with `role="alertdialog"` and `aria-modal`.
  - Title 19px. Body text, plus an optional field (for example Reason).
  - Actions on the right: Cancel (secondary), then the confirm action (danger fill `#B8382B`).
  - Keep the existing confirm text, required fields and the action call.
- **Check record dialog:** see 7.5.
- **Run progress (compact):** see 7.4.
- **Back link:** 14px/600, chevron-left icon, 32px tall.

---

## 5. Motion rules

### 5.1 Engineer view: live status only

Nothing decorative moves. The allowed motion:

1. **Live dot.** A solid dot with a pinging ring: `@keyframes ping { 0% { scale 1; opacity .55 } 80%, 100% { scale 2.6; opacity 0 } }`, 1.6s, `cubic-bezier(0,0,.2,1)`, infinite.
   - Use it only on things that are actually running now: the Running pill, the "Running now" card and the run detail status.
   - It is cyan on light (`#00798A` inside the pill, `#03B2CB` on the band and cards).
2. **Indeterminate progress bar.** A 4–6px track (`#E3F5F8` or `--tm-soft`), with a 35%-wide cyan segment sliding from −35% to 100% over 1.6s, ease-in-out, infinite.
   - Show it only while a run is running ("Claude is working" card, "Running now" card).
3. **Count-up.** Headline stat numbers (integers, optional `%`) count from 0 to their value once, 1.2s, ease-out-cubic, when they first render.
   - Do not replay it on re-render or polling refresh.
   - The final value must be the exact value from the data. Screen readers get the final value. Render the real value in the DOM and animate a visual copy, or set `aria-label`.

### 5.2 Business view: marketing motion, only when scrolled into view

- Elements enter (fade and rise 18px over 0.7s, staggered 0.1s) **only when they scroll into view**.
  - Use an IntersectionObserver with threshold 0.15 and unobserve after the first run.
  - Animations are paused until the element gets the "in view" class.
- Count-ups on marketing stats start when the number is 50% visible.
- Allowed continuous effects:
  - drifting background glows on dark heroes (`s-drift` 1–3)
  - twinkling stars
  - the rotating word in the Home hero
  - the Home pipeline nodes lighting in sequence
  - the logo marquee
  - the gradient border on the CTA band
  - gentle float on the hero product card
  - card hover lift and image zoom on hover
- Exact keyframes are in the `<style>` of `design/Main.html` and every `design/Biz*.html`.

### 5.3 Reduced motion (both views)

Under `@media (prefers-reduced-motion: reduce)`:
- Every animation and transition is off.
- Entrance-animated elements are fully visible with no transform.
- Count-ups show the final value immediately.
- The live dot is static.
- The progress bar shows a static 40% segment.

---

## 6. Business view, screen by screen

The Business view is a client-facing site that the marketing team walks clients through. Visual style:
- dark hero band with glows
- big Montserrat 800 headlines
- uppercase kicker labels
- photos with rounded corners
- light "airy" content sections alternating white, `#F7F9FC` and `#EEF6F8` tints
- cyan CTAs
- the dark footer

Photos are in `design/img/`:
- `hero.jpg`, `team.jpg`, `handshake.jpg`, `laptop.jpg`, `planning.jpg`, `testing.jpg`, `aiteam.jpg`
- They are stock photos used for the design. Confirm the licence, or replace them with Truminds-owned photos before production, and say which in the report.

For every Business page, open the matching `design/*.html` file and `screens/*.png`. They are the exact layout. Summary:

| Screen (design file) | Sections, top to bottom |
|---|---|
| **Home** (`Main.html`) | 1. Hero (dark, stars, drifting glows): pill "AI-augmented delivery teams from Truminds", H1 "AI that delivers. / People who decide." (second line cyan), lead, "Checked at every step: <rotating word>", CTAs "Book a demo" and "See how it works", tilted product card showing the 6-step pipeline (Requirements → Pull request) lighting in sequence, with floating chips "Threat model checked" and "Question sent to your product owner". 2. Marquee of 12 skill names. 3. The problem: kicker, H2, 3 numbered cards. 4. How it works: 4 numbered step cards. 5. Pods: tab switcher for 4 pods, a dark card with description, agent chips, accountable people, photo and CTA. 6. Trust ("Your code stays under your control"): dark, 3 points. 7. Results ("Measured, not promised"): 4 count-up stats. 8. Built by Truminds: photo collage and capability chips. 9. Gradient-border CTA band. 10. Footer. |
| How it works (`BizHowItWorks.html`) | Dark hero → 7 steps end to end → "Code decides, not the AI" → "Client code stays where it belongs" → CTA band |
| Skills (`BizSkills.html`) | Dark hero "16 AI skills, one for every step of delivery" → skill cards grouped by phase → CTA band |
| Pods (`BizPods.html`) | Dark hero "Ready-made AI delivery teams" → pod cards with photo → "Not sure which pod fits?" CTA. Superseded for the five forward-deployed pods by the [pods change spec](../pods-change/PODS-CHANGE-SPEC.md) |
| Impact (`BizInsights.html`) | Dark hero "Results you can share with clients" → count-up stats → PRs per month bar chart (bars grow in view) → most-used pods → capability map by role × phase |
| Get started (`BizGetStarted.html`) | Dark hero → "Four steps to a running pod" → repository card |
| Skill detail (`BizSkillDetail.html`) | Dark hero with skill name and "Step 4 of 11" → what it does, results, client value → link to the one-pager |
| Skill one-pager (`BizSkillOnePager.html`) | Printable/shareable page with a photo header. Owner-written text placeholders stay as "[To be written by the skill owner]" until real text exists. Do not invent it. |
| Pod detail (`BizPodDetail.html`) | Hero → agents and accountable people → 10 checked steps → what the client gets → good fit when → track record. Superseded by the [pods change spec](../pods-change/PODS-CHANGE-SPEC.md) §2.3 |
| Pod one-pager (`BizPodOnePager.html`) | Printable/shareable |
| Pod builder (`BizPodBuilder.html`) | Restyled builder. Same inputs and behaviour as today. |
| Capability map share (`BizCapabilityMap.html`) | Shareable "What Truminds AI delivers" page |
| Admin (`BizAdmin*.html`) | Same as Engineer admin (Section 8), with the Business top bar active state |

Rules for Business pages:
- **Client-facing pages show no internal ids**: no run ids, pseudonyms, key ids or grant ids. This is already the rule for the Business view. Keep it.
- Every number on a marketing page must come from the same source the current Business page uses. Examples: "11 AI skills in production", "53% pass first time", "7 pull requests delivered" and "1 client system served".
- If a number in the design has no data source today, render it from config/static content and flag it in the report. Never hard-code the sample numbers silently.
- Buttons with no existing target are "Book a demo", "Talk to us about this pod", "Download the overview" and "See how it works" (the last is an internal link: point it at the How it works route).
  - Wire them to the existing contact or link if one exists.
  - Otherwise render them as links to the How it works or Get started route and list them in the report as "needs target".

---

## 7. Engineer view, screen by screen

Style: the dark title band (3.3) and light dense content on `#F5F7FA`. Primary buttons are cyan. Motion follows 5.1.

### 7.1 Home (`EngineerHomeTop.html`)

From top to bottom:

1. **Title band:** H1 "Good to see you, {first name}" (Montserrat 32px/800), with the sub-line "Your runs, what needs you and the health of your systems.". On the right are the buttons "GitHub repo" (secondary) and "Install plugin" (primary, goes to Get started).
2. **Start a run strip:** a card containing "Start a run", the code block `/truminds:run <workflow> <ticket>` with copy, and "Runs in Claude Code on your laptop".
3. **Four stat cards** with count-up:
   - Active runs
   - Waiting on you (sub-line: "N questions · N approvals")
   - First-try pass (%, green; sub-line "Your last 30 steps")
   - PRs this month
4. **Main column:**
   - Table "My recent runs", with an "All runs" link to Monitoring and the columns Run (short id link, full id in `title`), Ticket, Workflow · step, Status pill, Next.
   - Then a dashed "Skills for your role" card with "Browse all skills". Its empty text is "No role on your profile yet. Ask an admin to set one."
5. **Side column, in this order:**
   - "Needs you": shows "Nothing is waiting on you." with a green check when empty.
   - "Running now in your systems": live dot, an "N runs" pill, the indeterminate bar and the latest running run line.
   - "My systems": system code plus a freshness pill (amber "Context pack missing" / green "Fresh · N days"), and the note "A stale pack caps confidence at Medium.".
   - "What's new": the plugin release line.

Every panel uses data the current Home already has. For any panel without a data source today ("Needs you", "Running now in your systems", "My systems", "What's new"):
- show it only if the data exists, or
- show its empty state,
- and list it in the report.

Do not add API endpoints.

### 7.2 Monitoring (`EngInsights.html` and tabs `EngMonitoringSkills.html`, `EngMonitoringUsage.html`, `EngMonitoringHealth.html`)

- Title band "Monitoring", with the sub-line "Runs, quality and health. Metadata only."
- Filters: Project, System and Period selects, plus the "Show names (each reveal is recorded)" checkbox. Keep the audit behaviour of the reveal exactly as it is.
- Tabs: Runs · Skill performance · Usage · Health. Keep the existing tab mechanism and URL.
- Runs tab:
  - Six stat cards with count-up: Running (cyan), Paused for input, Waiting for approval, Completed (green), Cancelled, Aborted (coral, with the sub-line of the abort code).
  - "Step outcomes" stacked bar with a legend. Colours: Pass `#3A7A1E`, Pass with findings `#344DA1`, Retry `#8A94A8`, Needs input `#D69A1F`, Escalate `#C2410C`, Abort `#B8382B`. The bar has `role="img"` and an aria-label listing the values.
  - Runs table with the columns Run, System, Ticket, Workflow, Step, Status (Running gets the live pill), Band, Engineer, Updated.
  - "Refreshes every 5 minutes. Times in your local time." Keep the real interval.
  - "Load more runs".
- The Skill performance, Usage and Health tabs are a restyle only. Same columns and charts.

### 7.3 Run detail · running (`EngRunRunning.html`)

- Title band:
  - back link "Monitoring"
  - H1 = run id (JetBrains Mono 24px), followed by the live "Running" pill
  - meta line "ticket · workflow version · system · engineer · context pack state"
  - buttons "Copy run id" and "Companion repo"
- Compact Run progress (7.4).
- Main column:
  - A "Now running" card with a cyan border `#9FD6DC`: "Claude is working", "On {engineer}'s laptop in Claude Code. This page only shows status.", the indeterminate bar and a "Next action" inset.
  - Then the Step details table.
- Side column: Pull request, Activity (7.6), Check record, Open questions, Tokens and cost.

### 7.4 Run progress (compact)

This replaces the tall tracker. It is one card with padding 16px.

- Line 1: "Run progress" (Montserrat 15px/700) and the summary ("7 of 7 steps done · run ended"), baseline-aligned.
- Line 2: a single horizontal row of steps. Each step is:
  - a 20px circle with a 2px border
  - next to it, the step key (13px/600) over the outcome (11px muted)
  - a 2px connector line to the next step that fills the remaining space, with 10px margins

Circle colours:
- Passed / PR opened: green fill `#3A7A1E` with a white check.
- With findings: blue fill `#344DA1` with a white check.
- No record: white fill, `#C9D0DE` border, grey connector.

The connector takes the colour of the step it leaves.

### 7.5 Run detail · completed (`EngRunCompleted.html`) and the check record dialog (`EngRunRecordDialog.html`)

- Title band: same as 7.3, with a "Completed" green pill.
- Compact progress (7.4).
- Main column:
  - Outcome card: "Completed", "PR #43 is in review" and the pill "Next: review the pull request".
  - Step details table with the columns #, Step, Skill (mono), Outcome, Confidence, Attempts, AI time and Record (a "View" link). It must fit without horizontal scroll at 1440px.
  - "Run metrics": 8 values in a grid.
- Side column: Pull request, Activity (7.6), Open questions.
- **The old side "Check record" card is removed.** Clicking **View** on a step opens the **check record dialog**:
  - Overlay: fixed, below the top bar, `rgb(6 11 26 / 45%)`.
  - Panel: 720px max, radius 16px, padding 26px, centred about 200px from the top, with `role="dialog"`, `aria-modal="true"` and `aria-label="Check record of {step}"`.
  - Header: "Check record · step N of M" (12px muted), H2 "{step} · {skill version}", and a close button (40px, X icon) on the right.
  - Body, two columns:
    - Left: pills for outcome, confidence band and "Hard gates passed". Below them, "Decided by tsl@{version} · signed with {key id short} · {attempts} attempt · {time}". Below that, three severity tiles: Blocker / Major / Minor counts.
    - Right: "Confidence signals" as key/value rows: S1 Evidence coverage, S2 Soft checks, S3 Reviewer score, S4 Open blockers, S5 Context, S6 Change risk.
  - Footer: "Previous step" and "Next step" buttons, and the hint "Arrow keys move between steps".
  - Behaviour:
    - Esc and the close button close the dialog and return focus to the View link that opened it.
    - The focus trap stays inside the dialog.
    - Previous/Next switch the shown step using the check-record data the page already loads for "View". If records are fetched per step today, Previous/Next trigger that same fetch.
    - Hide or disable Previous on the first step with a record and Next on the last.
  - Show exactly the fields the current check record shows. Fields in the design that do not exist in the data are hidden and listed in the report.

### 7.6 Activity list (run detail)

- Header: "Activity", with "Latest first · {n} events" on the right.
- The list shows the **latest three events**. Older events scroll inside the card:
  - max-height about 172px, `overflow-y: auto`, `overscroll-behavior: contain`, thin scrollbar
  - a bottom fade mask
  - `tabindex="0"` and an aria-label so the list is keyboard-scrollable
- Hint below: "Scroll for older events".
- Event dot colours: findings `#344DA1`, passed `#3A7A1E`, retry `#D69A1F`, neutral `#8A94A8`.

### 7.7 Other Engineer screens

These are a restyle only, with the same content and behaviour. Match the design files:
- How it works (`EngHowItWorks.html`)
- Skills (`EngSkills.html`)
- Pods (`EngPods.html`)
- Get started (`EngGetStarted.html`): numbered steps with commands, plus side cards "Before you start", "Development seats only" and "Need help?"
- Skill detail and its tabs Overview / Quality / Versions / Used in workflows (`EngSkillDetail*.html`)
- Pod detail (`EngPodDetail.html`)
- Pod builder (`EngPodBuilder.html`)

---

## 8. Admin screens and states (both views)

The admin screens are the same in both views apart from the top bar.

Screens:
- Overview (`*Admin.html`)
- Clients and consent (`*AdminClients.html`)
- Projects and systems (`*AdminProjects.html`)
- Role grants (`*AdminRoles.html`)
- Users and keys (`*AdminUsers.html`)

Each has:
- the title band
- the admin sub-nav (4 sections plus Overview)
- the note "Every action is audited. Use codes only; type a client name only in the client form."
- form cards in a grid, then the tables

State designs (match these exactly):

| State | File |
|---|---|
| Client form validation error | `*AdminClientsError.html`: the field error style, using the existing validation message |
| Client created | `*AdminClientsCreated.html`: green result banner above the forms |
| Withdraw consent confirm | `*AdminClientsWithdraw.html` |
| System created | `*AdminProjectsCreated.html` |
| Role granted | `*AdminRolesGranted.html` |
| Revoke role grant confirm | `*AdminRolesRevoke.html` |
| Keys panel open for a user | `*AdminUsersKeys.html` |
| Revoke signing key confirm | `*AdminUsersRevokeKey.html` |
| Deactivate user confirm | `*AdminUsersDeactivate.html` |

Admin rules:
- Do not change any admin request, permission prompt (for example Portal.Write consent on submit), validation, confirm requirement or audit behaviour.
- "You cannot grant a role to yourself" and every other guard stays exactly as it is.

---

## 9. Responsive rules

The designs are drawn at 1440px. Required breakpoints:

- **≥ 1200px:** as designed.
- **768–1199px:**
  - Side columns drop below the main column.
  - Stat grids use `auto-fit, minmax(200px, 1fr)`.
  - Marketing two-column heroes stack, with text first.
  - The top bar nav may scroll horizontally inside its row, or collapse into a "Menu" button. The bar stays one row and 64px tall.
- **< 768px:**
  - Single column with 20px page padding.
  - Tables keep horizontal scroll inside their region.
  - Dialogs are full-width with 16px margins.
  - The check record dialog's two columns stack.
  - The run progress row wraps, or becomes a vertical list.
- Nothing may cause page-level horizontal scroll at any width from 360px up.

---

## 10. Accessibility rules (WCAG 2.2 AA)

- Text contrast is at least 4.5:1, and 3:1 for large text and UI boundaries. White-at-76% on `#060B1A` passes.
- Every interactive element is at least 44 × 44px and has a visible focus ring: 2px `#22328A` on light, 2px `#7FDDE6` on dark, offset 2px.
- Landmarks: one `header`, `nav aria-label="Main"`, `main`, and `footer` on marketing pages.
- Semantics:
  - Tables use `th scope`.
  - Charts have text alternatives.
  - Status pills are not the only signal. The text is always present.
- Dialogs: focus trap, Esc to close, focus returns to the trigger. Background content is inert.
- Live regions:
  - Run status changes are announced politely if the page polls today.
  - Do not announce every count-up.
- Motion follows 5.3.

---

## 11. Content and data rules

- **Copy:**
  - Use the design copy for static explanatory text (headings, intros, help text, empty states).
  - For labels bound to behaviour (button actions, field labels, validation messages, status names coming from the API), keep the current wording unless the design changes it. If it does, keep the behaviour identical and list the wording change in the report.
- **Data:** every value comes from the same source it comes from today. The design shows sample data from the test portal (run ids, HMS-41, eng-dbe4, PR #43 and so on). **Never hard-code it.**
- Do not reveal anything the current page hides (names, pseudonyms, client names) or change who can see it.
- Hide empty sections only where the current page hides them. Otherwise use the empty-state text in the design.

---

## 12. Screen ↔ route ↔ file map

Live routes are from the test portal. `:id` means any id. Business and Engineer share routes; the view switch changes the rendering.

| Route | Business design | Engineer design |
|---|---|---|
| `/` | `Main.html` | `EngineerHomeTop.html` |
| `/how-it-works` | `BizHowItWorks.html` | `EngHowItWorks.html` |
| `/skills` | `BizSkills.html` | `EngSkills.html` |
| `/skills/:id` (+ tabs) | `BizSkillDetail.html`, one-pager `BizSkillOnePager.html` | `EngSkillDetail.html`, `EngSkillQuality.html`, `EngSkillVersions.html`, `EngSkillWorkflows.html` |
| `/pods` | `BizPods.html` | `EngPods.html` |
| `/pods/:id` | `BizPodDetail.html`, one-pager `BizPodOnePager.html` | `EngPodDetail.html` |
| `/pods/builder` | `BizPodBuilder.html` | `EngPodBuilder.html` |
| `/insights` (+ tabs) | `BizInsights.html` (Impact), share page `BizCapabilityMap.html` | `EngInsights.html`, `EngMonitoringSkills.html`, `EngMonitoringUsage.html`, `EngMonitoringHealth.html` |
| `/get-started` | `BizGetStarted.html` | `EngGetStarted.html` |
| `/runs/:id` | (not shown in Business today; keep as is) | `EngRunRunning.html`, `EngRunCompleted.html`, dialog `EngRunRecordDialog.html` |
| `/admin` | `BizAdmin.html` | `EngAdmin.html` |
| `/admin/clients` | `BizAdminClients*.html` | `EngAdminClients*.html` |
| `/admin/projects` | `BizAdminProjects*.html` | `EngAdminProjects*.html` |
| `/admin/roles` | `BizAdminRoles*.html` | `EngAdminRoles*.html` |
| `/admin/users` | `BizAdminUsers*.html` | `EngAdminUsers*.html` |

Any route or screen in the code that is not in this table keeps its behaviour, gets the new shell and tokens, and is listed in the report.

---

## 13. Acceptance checklist

The agent ticks every line in the report.

- [ ] Functional inventory taken before any change (see the prompt) and re-verified after.
- [ ] Existing tests, lint, type-check and build pass. No test was deleted or weakened to make it pass.
- [ ] Every route in Section 12 renders in both views, with no console errors.
- [ ] The top bar is sticky on every screen, and the view switch and account popover work.
- [ ] The sidebar is gone everywhere, and no route was lost with it.
- [ ] Business pages: entrance animations run only when scrolled into view, and count-ups run once.
- [ ] Engineer pages: motion only on live status, and count-ups run once (not on polling refresh).
- [ ] Reduced motion turns everything off (5.3).
- [ ] Run detail: compact progress, check record dialog from View (with focus handling), Activity shows 3 and scrolls.
- [ ] Admin: every form, validation error, confirm dialog and success state matches Section 8 and behaves as before.
- [ ] Responsive at 360, 768, 1024, 1440 and 1920px with no page-level horizontal scroll.
- [ ] Keyboard-only pass on every screen. Axe (or the repo's a11y tool) shows no new serious or critical issues.
- [ ] No hard-coded sample data, and no new API endpoints.
- [ ] `redesign-report.md` written at the repo root (Section 14).

---

## 14. `redesign-report.md` template

```markdown
# Redesign report

Branch: … · Commits: … · Date: …

## Summary
One paragraph: what was redesigned, and whether any functionality changed (expected answer: no).

## Functional inventory check
| # | Behaviour (route / component / handler / API call / guard) | Before | After | Status (same / changed / missing) | Evidence (test, manual step) |

## Functionality changed or missed  ← must be read before merge
For each item: what, where (file:line), why, user impact, how to restore, owner decision needed (yes/no).
Write "None" only if the inventory check above has no row other than "same".

## Design not implemented, or implemented differently
For each item: spec section, what the design shows, what was built, reason (no data source / no endpoint / technical / conflicts with Section 0).

## Wording changes on behaviour-bound labels
| Screen | Old text | New text |

## Data gaps (design shows data the app does not have)
| Screen | Element | What is needed |

## Placeholders and targets needed
CTA targets, stock photo licence status, owner-written text placeholders.

## Screens not in the spec
Routes or states found in the code that the spec does not cover, and how they were styled.

## Accessibility and responsive results
Tool output summary; widths tested; keyboard pass notes.

## Tests
Commands run, before and after counts, new tests added.

## Screenshots
Before/after per route (paths in the repo or the PR).
```
