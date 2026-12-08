# Kick-off prompt for Claude Code

| Field | Value |
| --- | --- |
| Status | Draft for owner review |
| Owner | Gaurav Saini |
| Approver | Puneet Singh Nanda |

Before you start, put the handoff folder in the repo at `docs/redesign/`. It must contain `REDESIGN-SPEC.md`, the `design/` folder (with `img/`) and the `screens/` folder. Then open Claude Code at the repo root and paste everything between the lines below.

---

You are redesigning the frontend of the Truminds AI Skill Library portal in this repository. This is a **visual redesign only. No functionality may change.**

## Inputs (read all of them before writing any code)

1. `docs/redesign/REDESIGN-SPEC.md` is the source of truth. Read it fully. Section 0 overrides everything else.
2. `docs/redesign/design/` is a static, clickable prototype of every screen.
   - Open `index.html`. Each `*.html` file has the exact markup and inline styles, so copy values from there and do not guess them.
   - `design/img/` has the photos.
3. `docs/redesign/screens/*.png` is a full-page screenshot of every design screen at 1440px wide. Look at the matching screenshot before and after you build each screen.
4. The live test portal at https://truminds-skills-test.onrender.com/ shows how the app behaves today, if you can reach it. The code in this repo is the real authority on behaviour.

## Step 1: Understand the repo and take a functional inventory (no code changes yet)

- Identify the stack: framework, router, styling approach, component library, state and data fetching, test tools, lint, type-check and build commands. Use what is there. Do not add a new UI framework or CSS library. You may add the three web fonts.
- Run the existing tests, lint, type-check and build. Record the results as the baseline.
- Write `docs/redesign/functional-inventory.md`, listing every behaviour that must survive:
  - **Every route**, including dynamic ones and query parameters, and what renders for each view (Business and Engineer).
  - **The view switch:** how it works, where it is stored, defaults and who sees which view.
  - **Every API call or data hook per screen:** endpoint, parameters, polling or refresh interval, caching.
  - **Every interactive element per screen:** buttons, links, tabs, filters, selects, checkboxes (including "Show names", whose reveal is audited), copy buttons, "Load more", "View", sort, search. For each, list its handler and its effect.
  - **Every form:** fields, defaults, validation rules and messages, submit handler, success and error handling, the permission or consent prompt on submit.
  - **Every confirm dialog and destructive action**, with its required fields.
  - **Role and permission gating:** nav items, admin, names reveal, Business hiding of internal ids.
  - **Loading, empty and error states.**
  - **Auth:** sign-in, sign-out, session and user/roles source.
  - **Analytics or telemetry events, `data-testid` and other selectors used by tests, aria attributes, keyboard shortcuts.**
  - **Anything else that does something.**
- Commit the inventory on a new branch called `redesign/portal-v2` before you change any UI code.

## Step 2: Build

Work in this order. Commit after each item with a clear message.

1. Design tokens (spec Section 2) in one place.
2. Shared shell (Section 3):
   - sticky dark top bar
   - view switch wired to the existing mechanism
   - account popover with name, roles and Sign out using the existing sign-out (no profile page)
   - reusable title band
   - marketing footer
   - remove the sidebar without losing any route it linked to
3. Shared components (Section 4) and motion utilities (Section 5):
   - an IntersectionObserver hook for scroll-in animation
   - a count-up that runs once and never replays on polling refresh
   - the live dot and the indeterminate bar
   - reduced-motion handling
4. Engineer screens (Section 7):
   - Home
   - Monitoring and its tabs
   - Run detail (running and completed), including the compact run progress, the check record dialog opened by "View" and the Activity list that scrolls after 3 items
   - the remaining Engineer screens
5. Admin screens and every state in Section 8, in both views.
6. Business screens (Section 6), with Home as the client-facing marketing site.
7. Responsive (Section 9) and accessibility (Section 10) pass across everything.

While building:

- **Change presentation, not behaviour.** Do not change:
  - API calls, endpoints, request or response handling, polling intervals
  - routing paths, permission logic, validation rules
  - analytics events, `data-testid` or other selectors the tests use
  - the order of steps in any flow
- If a component mixes logic and markup, keep the logic as it is and restyle or rewrap the markup.
- **Never hard-code the sample data in the designs** (run ids, ticket keys, pseudonyms, counts). Bind every value to the data source the current screen uses.
- **Do not add backend endpoints or new data fetching.** If the design shows something the data cannot support, either build the empty or hidden state or leave it out, and log it.
- If the design and existing behaviour conflict, behaviour wins. Log the conflict.
- Search box, CTA buttons with no target and other design elements with no existing function: follow the spec's instructions (render only if functional, or point at the stated fallback) and log them.
- Match the design files closely:
  - exact colours, font sizes and weights, spacing, radii and copy for static text
  - compare each finished screen with its `screens/*.png` at 1440px
- Every interactive element must be at least 44px, keyboard reachable, with a visible focus ring.
- Dialogs must trap focus, close on Esc and return focus to the trigger.
- Update existing tests only where markup changed. Never weaken an assertion or delete a test to make it pass. Add tests for:
  - the account popover
  - the check record dialog (open, Previous/Next, Esc, focus return)
  - Activity scrolling
  - count-up running once
  - reduced motion

## Step 3: Verify

- Re-run tests, lint, type-check and build. Everything that passed at baseline must still pass.
- Walk through `functional-inventory.md` line by line against the new UI, in both views and for each role you can simulate. Mark each line as **same**, **changed** or **missing**, with evidence: a test name or manual steps.
- Check every route at widths 360, 768, 1024, 1440 and 1920 with no page-level horizontal scroll. Check `prefers-reduced-motion`. Do a keyboard-only pass. Run the repo's accessibility tool or axe if it is available.
- Take before and after screenshots per route if you can run the app.

## Step 4: Report

Write `redesign-report.md` at the **repo root**, using the template in spec Section 14. It must clearly list, at the top, **every functionality that changed or was missed during the redesign**, each with:

- file:line
- why it changed or was missed
- user impact
- how to restore it

Write "None" only if every inventory line is "same". Also list:

- design elements not implemented or implemented differently
- wording changes on behaviour-bound labels
- data gaps
- CTA targets and placeholders still needed
- the stock-photo licence status
- any screens found in the code that the spec does not cover

Finish by giving me:

- a short summary
- the branch name
- the path to `redesign-report.md`
- the number of items in its "Functionality changed or missed" section

Do not merge or push to the main branch.

---
