# 0007 · Sample system lives in its own repository

- **Status:** Proposed
- **Date:** 2026-12-03
- **Deciders:** Puneet Singh Nanda
- **Related:** ADR 0004, TST-01 §4, TST-02

## Context
ADR 0004 put an order-tracking sample under examples/sample-system. The team now validates against a hospital management sample, [`sample-health-mgmt-app`](https://github.com/puneetsinghnanda/sample-health-mgmt-app), with its context pack and runs in [`cl-int-sys-smp2-companion`](https://github.com/puneetsinghnanda/cl-int-sys-smp2-companion). The in-repo copy was no longer used, and its dependencies still failed this repo's security audit.

## Decision
The sample brownfield system is the separate repository sample-health-mgmt-app (React + Node.js + PostgreSQL, invented data only), named `sample-system` in its companion's tsl.yaml. examples/sample-system and its CI workflow are removed. Its seeded defects SD-01 to SD-10 and tickets ABC-142 to ABC-180 are retired; their IDs are not reused.

## Consequences
The sample's tests run in its own CI, not here. There is no answer key or defect canary until one is added to the new sample. No client code or data may ever be added.
