# Redesign report

Branch: `redesign/portal-v2` · Commits: `c209af5` (inventory) … `257b8ee` (29 commits on top of `313fcfe`, plus this report update) · Date: 2026-12-02

## Summary

The portal front end (`portal/`) now uses the v2 visual system from `docs/redesign/REDESIGN-SPEC.md`:
- new tokens and fonts (Montserrat, Inter, JetBrains Mono)
- a sticky dark top bar with brand mark, test badge, the same nav, search and view switch, and an account popover
- dark title bands
- table cards, code blocks, pills and live/motion utilities (reveal, count-up once, live dot, indeterminate bar), all off under reduced motion
- a view-aware footer

Restyled screens:
- **Engineer Home, Monitoring (all four tabs), Skill detail tabs, Pod builder and Run detail:** follow the design closely. A second screen-by-screen audit (every `docs/redesign/screens` file against the demo) fixed the remaining layout gaps. Run detail has the compact progress, the check-record dialog and the scrolling Activity list.
- **Admin, in both views:** follows `EngAdmin*.html` and `BizAdmin*.html`: tabs straight under the band, list filters in the card head, tables edge to edge.
- **Business view, every page:** rebuilt section by section to its design file: Home (`Main.html`), Skills, Skill detail, Pods, Pod detail, Impact, How it works, Get started, and the printable pod one-pager and capability map sheets (`Biz*.html`). They use the design's own photos from `docs/redesign/design/img` (see Placeholders: licence).
- **Engineer inner pages:** Skills (now a table), Skill detail, Pods, Pod detail, How it works and Get started follow their `Eng*.html` files: compact title band, outlined chips, numbered workflow tiles.
- **Every other screen:** takes the dark band and the v2 components.

No API call, endpoint, polling interval, route, guard, validation rule, auth flow or analytics changed. The diff touches nothing under `src/api`, `src/app/routes.tsx`, `src/auth`, `src/config`, `src/lib` or `src/mocks`.

Some behaviour-bound presentation did change. There are **10 items** under "Functionality changed or missed", mostly on Run detail (the check record moved into a dialog), the account popover and the Business Home hero. The owner has decided 8 of them; items 1 (show the record before clicking View) and 5 (building-blocks section) are still open. The photo licence (Placeholders) also needs confirming before merge.

## Functional inventory check

IDs refer to `docs/redesign/functional-inventory.md`. "Tests" means the Vitest suite (`src/**/*.test.tsx`, 325 passing); "e2e" means Playwright (49 passing).

| # | Behaviour | Before | After | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| F-01–F-17 | Routes, view-dependent screens, redirects, NotFound | as inventoried | unchanged (`routes.tsx` untouched) | same | roles.test, navigation.spec |
| F-20 | Skip link | present | present | same | a11y.test |
| F-21 | Focus h1 on route change | yes | yes (TitleBand renders the h1 through PageTitle) | same | navigation.spec |
| F-22, F-23 | Loading, no-access and error shells | as inventoried | same, restyled | same | roles.test (no grant) |
| F-24 | Test environment banner | banner | banner plus a "Test" badge in the brand | same | manual |
| F-25 | Insights-behind banner, 60s status poll | yes | yes | same | screens.test states |
| F-26 | Demo banner slot | yes | yes | same | demo build |
| F-27 | Footer build line and Need help | every screen | every screen; Business view adds the dark marketing footer above it | same | screenshots |
| F-28 | Brand link aria-label | yes | yes | same | a11y.test |
| F-29 | Main nav, one active item | yes | yes | same | roles.test, navigation.spec |
| F-30 | Top-bar search | yes | yes (placeholder now "Search"; accessible name unchanged) | same | roles.test search |
| F-31 | View switch | yes | yes, segmented style | same | roles.test |
| F-32 | User chip: initials, role label, Sign out | inline in the bar | in an account popover: name, role label, session roles, Sign out (same handler) | **changed** | AccountMenu.test |
| F-33 | No sidebar | none | none | same | — |
| F-34 | Document titles | yes | yes | same | PageTitle unchanged |
| F-40–F-55 | Data calls per screen, staleness, polling, retries | as inventoried | unchanged; no new query, the same hooks with the same params | same | `git diff c209af5 -- portal/src/api` is empty |
| F-60 | Home Engineer H1 and buttons | "Welcome back", "Install the plugin", "Open GitHub repo" | "Good to see you, {first name}", "Install plugin", "GitHub repo"; same targets | **changed** (wording) | screens.test |
| F-61 | Run command chip with copy | yes | yes (code block) | same | screens.test |
| F-62 | Stat tiles | My active runs, Waiting on me, … | Active runs, Waiting on you, First-try pass, PRs this month; same values and null text; count-up once | **changed** (wording) | Motion.test |
| F-63 | My runs table | "My runs", "All runs →" | "My recent runs" table card, "All runs"; same columns and links | **changed** (wording) | screens.test |
| F-64 | Skills for your role | as inventoried | same cards; link "Browse all skills"; no-role text "No role on your profile yet. Ask an admin to set one." | **changed** (wording) | screens.test |
| F-65 | Waiting on me | as inventoried | titled "Needs you"; same items; empty state has a green check | **changed** (wording) | screens.test |
| F-66 | What's new | yes | yes | same | — |
| F-67 | My systems pack badge | "Context pack fresh · signed N days ago" | "Fresh · N days ago" / "Context pack {status} · …" | **changed** (wording) | screenshot |
| — | My runs (new side panel) | — | latest of my 5 recent runs, any status, with its status pill; live dot and bar only while it is running; hidden when I have no runs | **changed** (new) | screenshot |
| F-70 | Home Business hero | H1 "Reusable AI skills…", "See how it works", "Explore pods", example check card | H1 "AI that delivers. People who decide.", "Book a demo", "See how it works", illustrative pipeline card | **changed** | roles.test, a11y.spec |
| F-71 | Impact numbers | 4 tiles | the same 4 values as count-up results | same | screenshot |
| F-72 | Four building blocks (static) | section | replaced by the design's Problem / Four moves / Trust sections | **changed** | — |
| F-73 | Skill search form, role tiles, domains | yes | role tiles and domains unchanged; the search form is removed at the owner's request (the top-bar search and the Skills page search remain) | **changed** | screens.test |
| F-74 | Featured pods (≤3) | cards | tab switcher over the same ≤3 pods; "View pod", "All pods"; same empty text | same (layout) | screenshot |
| F-75 | CTA band | Open capability map; Request a pilot if configured | same, plus "Book a demo" | same | — |
| F-80, F-81 | Skills search, chips, count, cards | yes | yes | same | screens.test |
| F-85 | Skill detail back link | "← All skills" | chevron icon + "All skills" (accessible name "All skills") | **changed** (name) | — |
| F-86–F-88 | Skill detail actions, tabs, tiles | yes | yes | same | screens.test |
| F-90 | Pods page | yes | yes | same | — |
| F-91 | Pod detail | back "← All pods" | back "All pods"; Running rows use the live pill | **changed** (name) | — |
| F-92 | One-pager | "← Back to the pod" | "Back to the pod" | **changed** (name) | — |
| F-93 | Builder | static notice | same notice on the title band; back "All pods" | **changed** (name) | — |
| F-100 | Insights Business | yes | yes; the "Share with a client" button in the capability map head is removed at the owner's request ("Share capability map" in the hero still opens the share page) | **changed** | screens.test |
| F-101 | Share page | "← Insights" | "Insights" | **changed** (name) | — |
| F-102 | Monitoring filters, tabs, Show names | yes | yes; filters sit under the band | same | screens.test, a11y.spec |
| F-103 | Runs tab tiles, outcomes bar, table, Load more | yes | yes; the outcomes legend is a coloured list; Running pill has the live dot | same | screens.test |
| F-104–F-106 | Skills / Usage / Health tabs | yes | yes | same | screens.test |
| F-107 | Footer note | "Views refresh every 5 minutes. Times are in your local time." | "Refreshes every 5 minutes. Times in your local time." | **changed** (wording) | — |
| F-108 | Improvement report back link | "← Skill performance" | "Skill performance" | **changed** (name) | — |
| F-110 | Run detail back link | "← Monitoring" | "Monitoring" (e2e selector updated) | **changed** (name) | navigation.spec |
| F-111 | Copy run id, Companion repo | yes | yes, in the band | same | — |
| F-112 | Progress card, labels, Pause motion, Live | yes | compact layout; same aria-live text, `role=img` label, step list and `aria-current` | same | screens.test |
| F-113 | Now card | yes | yes | same | screens.test |
| F-114 | Step table View selects the side record; newest record shown by default | aria-pressed select | View opens a modal dialog (`aria-haspopup=dialog`); nothing shown by default | **changed** | screens.test (dialog tests) |
| F-115 | Check record panel fields | side card | the same fields in the dialog, plus severity tiles; Previous/Next and arrow keys | **changed** | screens.test, accessibility.spec |
| F-116 | Approvals table | yes | yes, table card | same | — |
| F-117 | PRs, tokens and run metrics cards | main column | PRs and tokens in the side column; run metrics in main | same (position) | screens.test |
| F-118 | Activity first 8, Show all / Show fewer | toggle | every item listed; scrolls inside the card past 3 | **changed** | screens.test |
| F-119 | Open questions | yes | yes | same | screens.test |
| F-120 | Show names on Run detail | under the page | bottom of the main column | same | — |
| F-121 | Loading, error and empty states | yes | yes, with the title band | same | roles.test (Run not available) |
| F-130, F-131 | Get started, How it works | yes | yes (dark band) | same | screenshots |
| F-140 | Admin frame | H1, sub, nav, audit note | in the title band; same nav name and audit sentence | same | admin.test, admin.spec |
| F-141–F-147 | Admin forms, validation, lists, paging | yes | yes, unchanged handlers and messages | same | admin.test, admin.spec |
| F-148 | ConfirmDialog | alertdialog, focus and Esc | same; the confirm button is a filled danger style | same | admin.test |
| F-150–F-154 | Gating | yes | yes | same | roles.test |
| F-160–F-162 | Section, StatTile null text, status words with icons | yes | yes | same | screens.test |
| F-170, F-171 | Auth | yes | yes | same | untouched |
| F-180 | No analytics, no `data-testid` | yes | yes | same | grep |
| F-181 | Keyboard: tabs, search Esc, dialogs, skip link | yes | yes, plus the record dialog (trap, Esc, arrows, focus return) and the account popover (Esc, focus return) | same | AccountMenu.test, screens.test |
| F-182 | Tables in focusable labelled regions | yes | yes (TableCard wraps TableRegion; the card itself is not a landmark) | same | a11y.test |
| F-183 | Print styles | yes | yes; print views stay light | same | — |

## Functionality changed or missed  ← must be read before merge

1. **The check record moved from a side card into a dialog, and no record is shown by default.**
   - **Where:** `portal/src/screens/RunDetail.tsx:338` (state), `:447` (View trigger), `:662` (dialog); `portal/src/screens/run/record.tsx:210` (`RecordDialog`).
   - **Why:** spec §7.5 ("check record dialog opened by View").
   - **Impact:** before, the newest record was visible on load; now it takes one click on View. All fields are still there, plus Previous/Next.
   - **How to restore:** render `RecordBody` for `withRecords.at(-1)` in a side card and keep the dialog for View.
   - **Owner decision needed:** yes.
2. **Activity "Show all N" / "Show fewer" toggle removed.**
   - **Where:** `portal/src/screens/RunDetail.tsx:265`, `:279`.
   - **Why:** spec §7.5 (the list scrolls after 3 items).
   - **Impact:** every event is always in the DOM inside a focusable scroll region, so nothing is hidden. The expanded/collapsed state no longer exists.
   - **How to restore:** put back `FEED_LIMIT = 8` and the toggle button.
   - **Owner decision needed:** yes.
3. **The role label and Sign out moved into the account popover, which shows the user's own full name.**
   - **Where:** `portal/src/app/AccountMenu.tsx:42`.
   - **Why:** spec §3.2.
   - **Impact:** Sign out and the role label take one more click. The bar itself still shows initials only. The popover shows `display_name`, which the old test title ("never the full own name") did not allow in the bar. It is the user's own name, per SDD-09 "own name only".
   - **How to restore:** show `me.role_label` next to the avatar, or render the pseudonym instead of `display_name` in the popover.
   - **Owner decision:** accepted 2026-12-02. The name comes from `/v1/me`, which is already loaded, so no API call is added.
4. **Business Home hero: the "Explore pods" button and the example check card were removed.**
   - **Where:** `portal/src/screens/HomeBusiness.tsx:247`.
   - **Why:** spec §6 (Main.html hero).
   - **Impact:** `/pods` is still reachable from the nav, the pods section ("All pods", "View pod") and the footer.
   - **How to restore:** add `<Link className="tm-btn btn-on-dark" to="/pods">Explore pods</Link>` to the hero.
   - **Owner decision needed:** yes.
5. **Business Home "What is inside the library" (four building blocks) removed.**
   - **Where:** `portal/src/screens/HomeBusiness.tsx:289` onward (replaced by Problem, Four moves and Trust).
   - **Why:** spec §6 section list.
   - **Impact:** that static explanation is no longer on Home. How it works still covers it.
   - **How to restore:** bring back the `BLOCKS` section from `313fcfe`.
   - **Owner decision needed:** yes.
6. **Back links lost the "←" glyph from their accessible name.**
   - **Where:** `portal/src/components/TitleBand.tsx:6` (`BackLink`). Used on Skill detail, Pod detail, the one-pager, the builder, the share page, the improvement report and Run detail.
   - **Why:** spec §4 (chevron back link).
   - **Impact:** screen readers now announce "All skills" rather than "← All skills". Selectors that included the arrow break; one e2e selector was updated.
   - **How to restore:** add the text "← " back in place of the icon.
   - **Owner decision needed:** no.
7. **Engineer Home behaviour-bound labels reworded (F-60 to F-67).**
   - **Where:** `portal/src/screens/HomeEngineer.tsx:121`, `:126`, `:129`, `:151`, `:293`, `:89`.
   - **Why:** spec §7.1 wording.
   - **Impact:** the same targets and values with new text. Tests were updated (H1 and table name).
   - **How to restore:** revert the strings.
   - **Owner decision needed:** no.
8. **Monitoring refresh note reworded.**
   - **Where:** `portal/src/screens/InsightsEngineering.tsx:587`.
   - **Why:** design text.
   - **Impact:** wording only.
   - **How to restore:** revert the string.
   - **Owner decision:** accepted 2026-12-02.
9. **New CTAs with no target of their own: "Book a demo" and "Talk to us about this pod".**
   - **Where:** `portal/src/screens/HomeBusiness.tsx:218` and `:219`.
   - **Why:** spec §6. These go to the pilot mailto when `VITE_PILOT_MAILTO` is set, otherwise to `/get-started`.
   - **Impact:** without the mailto, both land on Get started.
   - **How to restore:** set a real target.
   - **Owner decision needed:** yes (marketing target).
10. **New "My runs" side panel on Engineer Home** (the design calls it "Running now in your systems").
    - **Where:** `portal/src/screens/HomeEngineer.tsx` (side column, between "Needs you" and "My systems").
    - **What it shows:** the latest of my 5 most recent runs (the same data as the "My recent runs" table), whatever its status, with its status pill and a "N running" badge when any of the 5 are running. The live dot and indeterminate bar show only while that latest run is running.
    - **Impact:** it never shows teammates' runs, because there is no data source for runs across my systems and no new fetching is allowed.
    - **How to restore:** remove the panel.
    - **Owner decision:** 2026-12-02, titled "My runs", not limited to active runs.

## Design not implemented, or implemented differently

- **§6 Skill detail "Step N of M" strip:** the position comes from the skill's first workflow (`s.workflows[0]`). The other steps are shown as unlabelled markers.
  - Reason: their names would need a new fetch.
- **§6 photos:** only the design's own photos are used, in the places the design puts them: Home (testing, team), Pods (aiteam), How it works (planning), Get started (handshake, team), Pod detail (testing), pod one-pager (aiteam), skill one-pager print header (laptop), capability map sheet (team). `hero.jpg` is not used by any design page and was not copied.
- **§6 Home marquee:** shows role and SDLC-phase names from `/v1/catalogue/summary` instead of 12 skill names.
  - Reason: Home Business loads no skill list, and adding one would be new data fetching.
- **§6 Home pods tabs:** the design has 4 tabs; the app shows up to 3.
  - Reason: the existing featured query is `limit=3`.
- **§6 Home results:** "10 checked steps" and "0 merges without a person" are omitted.
  - Reason: there is no data source, and the numbers must not be hard-coded.
- **§6 "Download the overview":** not rendered.
  - Reason: there is no overview document.
- **§6 Built by Truminds:** the team photo and the "Since 2018 · engineering for the connected world" card are shown as static design copy.
- **§7.1 "Running now in your systems":** built as "My runs" (owner decision). It shows the latest of my recent runs at any status, because the data covers my runs only.
- **§8 Admin "Client not created" / "Client … created" banners:** the design shows them above the form grid; the app keeps each form's result or error panel inside its own card (restyled like the design's banner). Moving them up would mean lifting each form's state to the page. Inline field errors and focus on the first error work as before.
- **Admin "Keys of …" card:** the design has a "Close" link in its head. Not added (new behaviour); the row's "Keys" button still toggles the card.
- **Admin wording:** the band and card sub-texts keep their current, longer wording (the design shortens them); headings and labels are unchanged.
- **Skill detail "Open workflow" links:** not added. There is no workflow page to link to.
- **Business skill one-pager:** the design draws it as a separate sheet page. There is no such route, so the Business Skill detail page prints as that sheet instead (brand line, "Skill one-pager", where it is used, three results, the two owner-written lists, "Aggregates only · no client names · {generated date}"). The on-screen page is unchanged.
- **Business Pod builder tiles:** the six agent tiles (BA, SA, DV, QA, SE, UX) are a decorative, `aria-hidden` illustration copied from the design, not data.
- **Page width:** the content container is 1440px (token `--tm-page-max: 1520px` including 40px side padding), wider than the design's 1120px, at the owner's request (2026-12-02) to use more of large screens. Narrow screens are unchanged.
- **§3.2 Search:** kept in the top bar, because it is functional (F-30). The placeholder is shortened to "Search".
- **Print views** (pod one-pager, capability map share): on screen they follow the design (short dark band, white sheet with a photo header and brand line). Print hides the band and prints a plain document.
- **Run detail (EngRunRunning, EngRunCompleted):** reworked to the designs: "Copy run id" and "Companion repo" buttons, a one-row stepper with joining lines, a simpler Now card and a compact completed card ("PR #N is in review" when the run has an open PR, with "Next: …" from the next action), "Step details" table that fits its card, run metrics as a figure grid, and the side column ordered Pull requests, Activity, Open questions, Tokens. Kept from before: "Pause motion / Live" (the pause control is needed for the live animation), the Approvals card, and "Pull requests" as the heading (a test names it). Runs with many long step names (11 in the demo) scroll the stepper sideways inside its focusable region; the design only shows 7 short names.
- **Engineer Pods:** the three persona strips (Business unit, Engineers, Delivery managers) are not in `EngPods.html` and were dropped. They were static text.
- **Engineer Get started:** the "Development seats only" commands stay in a collapsed note in the side column. The design shows them open, but the content module requires them to be collapsed (DEV-01).
- **Engineer Skills table:** the Version column shows `{skill id} v{version}` (the design shows the version only), because the existing test expects the id and version together.

## Wording changes on behaviour-bound labels

| Screen | Old text | New text |
| --- | --- | --- |
| Home Engineer | Welcome back | Good to see you, {first name} |
| Home Engineer | Install the plugin | Install plugin |
| Home Engineer | Open GitHub repo | GitHub repo |
| Home Engineer | My active runs / Waiting on me | Active runs / Waiting on you |
| Home Engineer | my last N steps | Your last N steps |
| Home Engineer | My runs / All runs → | My recent runs / All runs |
| Home Engineer | All skills → | Browse all skills |
| Home Engineer | Waiting on me (side) | Needs you |
| Home Engineer | Context pack fresh · signed N days ago | Fresh · N days ago |
| Home Engineer | No agent role on your profile… | No role on your profile yet. Ask an admin to set one. |
| Home Business | Reusable AI skills that deliver the whole SDLC, with proof at every step | AI that delivers. People who decide. |
| Monitoring | Views refresh every 5 minutes. Times are in your local time. | Refreshes every 5 minutes. Times in your local time. |
| Back links | ← All skills, ← All pods, ← Monitoring, ← Insights, ← Skill performance, ← Back to the pod | the same without "←" (chevron icon) |
| Top bar | Search skills, roles, pods (placeholder) | Search (the accessible name is unchanged) |
| Home Business, CTA | (none) | Bring AI-augmented delivery to your next release |
| Get started Business H1 | Use the library in your next engagement | Take AI-augmented delivery to your next client |
| Get started Engineer H1 | Install tsl and start your first run | Get started |
| Skills Business H1 | Skills | {N} AI skills, one for every step of delivery (N from the catalogue summary) |
| Skills Engineer | Catalogue / Skills / View source on GitHub | Skills / {N} skills in production, pilot and draft / View on GitHub |
| Pods Engineer H1 | AI-augmented pods | Pods |
| Impact H1 | Impact and capability | Results you can share with clients |
| Capability map share H1 | Capability map | What Truminds AI delivers |
| Pod detail Engineer | Make every decision | They make every decision. |
| Run detail | Steps (table title) | Step details |
| Run detail | (run id code chip) | Copy run id (button) |
| Skill detail inputs | {input} · required / optional | {input} with a Required / Optional pill |
| Skill detail Versions | Change (column) | What changed |
| Pod builder Business H1 | Build a pod | Build your own pod (Engineer keeps "Build a pod") |
| Pod builder lead | The builder will let you pick … | Pick the AI agents an engagement needs … (design copy) |
| Admin band | ADMIN kicker | (none) |

## Data gaps (design shows data the app does not have)

| Screen | Element | What is needed |
| --- | --- | --- |
| Home Engineer | Running now in your systems (built as "My runs") | the running runs across my systems on `/v1/me/home`, if ever wanted |
| Home Business | 4th pod tab | featured pods `limit=4`, or accept 3 |
| Home Business | "10 checked steps", "0 merges without a person" | a source or approved static content |
| Home Business | Marquee of skill names | a skill-name list in `/v1/catalogue/summary` |

## Placeholders and targets needed

- **CTA targets:** "Book a demo" and "Talk to us about this pod" use `VITE_PILOT_MAILTO` or fall back to `/get-started`, and need a real target. "Download the overview" was not built; it needs a document.
- **Photos: licence to confirm before merge.** The six photos in `portal/src/assets/photos/` are copied unchanged from `docs/redesign/design/img`, as the owner asked ("use the images in the design, no other images"). Their licence is not recorded anywhere in the repo. Confirm the source and licence, or replace them with Truminds-owned photos at the same paths; no code change is needed.
- **Owner-written text:** the skill and pod one-pagers keep "The skill owner has not written this yet." as before. No text was invented.

## Screens not in the spec

- **NoAccess, AuthCallback, the app-load error shell, NotFound:** NotFound uses the title band; the others keep their markup on the v2 tokens.
- **Improvement report:** dark band and chevron back link.
- **Demo banner (demo build only):** unchanged, below the top bar.

## Accessibility and responsive results

- **Axe:** vitest-axe on every screen in both views, and the Playwright accessibility spec (axe-core). All pass. One violation was fixed on the way: `landmark-unique` on table cards, which are now plain containers around the labelled table region.
- **Widths 360, 768, 1024, 1440 and 1920:** 21 routes in both views, including every rebuilt Business and Engineer page and both print sheets, (script `widths.mjs`) showed no page-level horizontal overflow at any width. Wide tables scroll inside their focusable regions. Undersized targets found and fixed to 44px: top-bar search, view switch, copy buttons, admin sub-nav, and link-styled buttons ("View", "Show as table").
- **Keyboard:**
  - The account popover closes on Esc, outside click, focus leaving it, and route change; focus returns to the avatar.
  - The record dialog traps Tab, closes on Esc and the close button with focus back on View, and supports arrow keys.
  - Tabs keep their arrow, Home and End behaviour.
  - The skip link works.
- **Reduced motion:** checked in Chromium with `reducedMotion: 'reduce'`: zero running animations on Home (both views) and Run detail, no hidden reveals, and count-ups render the final value. Unit tests cover count-up running once and the reduced-motion path.
- **Admin result and error panels:** an inline padding hid the first word under the status icon; fixed.
- **Contrast:** `check:tokens` passes on 68 pairs (34 before). Axe found one more on the rebuilt Home (the "Illustrative" label on the dark pipeline card, 4.48:1); fixed.

## Tests

Unit tests run on Node 20; Node 24's jsdom AbortSignal breaks MSW, at baseline too.

| Command | Before | After |
| --- | --- | --- |
| `npm run lint` | pass | pass |
| `npm run typecheck` | pass | pass |
| `npm run check:tokens` | pass (34 pairs) | pass (68 pairs) |
| `npm run check:api` | pass | pass |
| `npm run build` | pass | pass |
| `vitest run` (Node 20) | 312 / 312 | 326 / 326 |
| `playwright test` | not run at baseline | 49 / 49 (axe spec re-run after the last fix: 36 / 36) |

**New tests:**
- `src/app/AccountMenu.test.tsx` (5): open, contents, Esc and focus return, outside click, route change, sign-out clears the cache.
- `src/components/Motion.test.tsx` (5): parseCount, count-up once and no replay, no start from 0 later, reduced motion, no matchMedia.
- `src/screens/screens.test.tsx` (+4): Pod builder in the Engineer view (H1, notice, back link); record dialog open, Previous/Next, arrows, Tab trap, Esc and focus return; close button and focus return; Activity scrolls and lists every item.

**Updated tests (markup changed, assertions kept):**
- Home H1 texts in both views
- the "My recent runs" table name
- the role label is read inside the popover
- record assertions open the dialog first
- the e2e back-link name
- the e2e record test also checks Esc and focus return
- H1 expectations that follow the design wording above: Skills (Business), Impact (unit and e2e), capability map share, Get started (Engineer, e2e), Pods (Engineer, e2e), Pod builder (Business)

No test was deleted or weakened.

## Screenshots

After screenshots for 1440px (and 390 or 1024px where noted) are in `docs/redesign/after/`. Before screenshots were not captured. Compare against `313fcfe` with `npm run demo`.
