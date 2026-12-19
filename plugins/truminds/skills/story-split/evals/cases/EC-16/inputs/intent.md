---
schema: intent.v1
run_id: run_01JB7H8J9KMNPQRS2C3D4E5F6G
step: req
attempt: 1
skill: requirement-review@1.0.0
inputs:
- path: artifacts/ABC-216/run_01JB7H8J9KMNPQRS2C3D4E5F6G/ticket.md
  sha256: 5b1e0c9a7d3f4e2b8a6c1d0e9f8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c3d2e1f0a
- path: context/intent-baseline.md
  sha256: 14c009ff2117f31a397b10661a3d302d312b361be0f2d5efaa99a71a8f04ee35
pack_sha:
  sample-orders: 3f36a5649b4d7545324a1d7676d94189569e49ea
claims: []
trace: &id001
- REQ-1
- REQ-2
- REQ-3
known: *id001
assumed: []
unknown: []
requirements:
- id: REQ-1
  title: Order count per customer
  type: functional
  status: known
  statement: The customer list shows, for each customer, the number of orders that customer has placed.
  cites:
  - artifacts/ABC-216/run_01JB7H8J9KMNPQRS2C3D4E5F6G/ticket.md#L8
- id: REQ-2
  title: Customers without orders stay listed
  type: functional
  status: known
  statement: A customer who has placed no orders is still listed, with an order count of zero.
  cites:
  - artifacts/ABC-216/run_01JB7H8J9KMNPQRS2C3D4E5F6G/ticket.md#L9
- id: REQ-3
  title: Total spent per customer
  type: functional
  status: known
  statement: The customer list shows each customer's total spent across all their orders, in the shop's money format with thousands separators and two decimals.
  cites:
  - artifacts/ABC-216/run_01JB7H8J9KMNPQRS2C3D4E5F6G/ticket.md#L10
  - context/intent-baseline.md#money-format
unknowns: []
questions: []
glossary: []
---
# Requirements review: ABC-216

## Summary
Invented fixture. The customer list gains an order count and a total spent per customer.

## Requirements
- REQ-1 Order count per customer (known): The customer list shows, for each customer, the number of orders that customer has placed.
- REQ-2 Customers without orders stay listed (known): A customer who has placed no orders is still listed, with an order count of zero.
- REQ-3 Total spent per customer (known): The customer list shows each customer's total spent across all their orders, in the shop's money format with thousands separators and two decimals.

## Known
- REQ-1: stated in the ticket.
- REQ-2: stated in the ticket.
- REQ-3: stated in the ticket; the money format is in the intent baseline.

## Assumed
- None.

## Unknown
- None.

## Open questions
- None.

## Out of scope
- None.
