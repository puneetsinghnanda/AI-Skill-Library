---
schema: context-section.v1
section: architecture
owner: tl-7a1c
origin: human
status: reviewed
verified_at:
  sample-fleet: a1b2c3d4e5f60718293a4b5c6d7e8f9012345678
---
# Architecture {#architecture}

## Components {#components}
The web app calls the api over HTTP. The api owns the vehicles and drivers tables.
Sources: context/generated/module-map.json#module:sample-fleet:api/src/vehicles

## Authentication {#authentication}
Fleet managers sign in with a session cookie.
Sources: sample-fleet:api/src/auth/session.js#L10
