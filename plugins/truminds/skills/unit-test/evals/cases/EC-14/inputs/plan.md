---
schema: change-plan.v1
step: plan
skill: change-plan@1.0.0
run_id: run_01JB2C3D4E5F6G7H8J9KMNPQRS
attempt: 1
inputs: []
pack_sha:
  sample-orders: 946757d95bc8a4526d0fa52f69a5461b9f752c90
requirements:
- id: REQ-1
  title: Add an order note
  type: functional
  status: known
  statement: Staff can add a note to an order with POST /api/orders/:id/notes.
  cites: &id001
  - artifacts/ABC-241/run_01JB2C3D4E5F6G7H8J9KMNPQRS/ticket.md#L6
unknowns: []
questions: []
glossary: []
acceptance_criteria:
- id: AC-1
  reqs:
  - REQ-1
  text: Given an existing order, when a note is posted, then the response is 201 and
    holds the note text.
  cites: *id001
- id: AC-2
  reqs:
  - REQ-1
  text: Given an existing order, when an empty note is posted, then the response is
    400 and nothing is saved.
  cites: *id001
components:
- id: CO-1
  name: notes service
  module: api/src/notes
  change: new
  serves:
  - REQ-1
---
# Change plan: ABC-241

## Requirements
- REQ-1: staff can add a note to an order.

## Acceptance criteria
- AC-1: a posted note returns 201 with its text.
- AC-2: an empty note returns 400 and nothing is saved.

## Components
- CO-1: notes service.
