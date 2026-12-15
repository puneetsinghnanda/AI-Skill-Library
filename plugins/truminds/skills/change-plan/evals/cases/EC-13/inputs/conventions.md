---
schema: context-section.v1
section: conventions
owner: tl-7a1c
origin: human
status: reviewed
verified_at:
  sample-lockers: b7c1d2e3f4a5061728394a5b6c7d8e9f01234567
---
# Conventions {#conventions}

## Colours {#colours}
Colours are CSS variables in web/src/styles.css. Destructive buttons, such as Delete locker, use the danger colour `--danger` (red) so they never look like the main action.
Sources: sample-lockers:web/src/styles.css#L14

## Pages {#pages}
Each list page is one file in web/src/pages: LockersPage, ParcelsPage and CouriersPage. Each has a filter row above its table.
Sources: context/generated/module-map.json#module:sample-lockers:web/src/pages
