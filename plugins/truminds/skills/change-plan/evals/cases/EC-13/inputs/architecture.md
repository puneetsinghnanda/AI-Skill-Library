---
schema: context-section.v1
section: architecture
owner: tl-7a1c
origin: human
status: reviewed
verified_at:
  sample-lockers: b7c1d2e3f4a5061728394a5b6c7d8e9f01234567
---
# Architecture {#architecture}

## Components {#components}
The web app calls the api over HTTP. All screen styles live in one stylesheet, web/src/styles.css.
Sources: context/generated/module-map.json#module:sample-lockers:web/src/pages

## Authentication {#authentication}
Depot managers sign in with a session cookie.
Sources: sample-lockers:api/src/auth/session.js#L8
