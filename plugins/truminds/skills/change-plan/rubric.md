---
schema: rubric.v1
skill: change-plan
criteria:
- {id: CP-R1, name: Completeness, weight: 0.12}
- {id: CP-R2, name: Atomic and testable requirements, weight: 0.10}
- {id: CP-R3, name: Honest status, weight: 0.15}
- {id: CP-R4, name: Conflicts surfaced, weight: 0.08}
- {id: CP-R5, name: Question quality, weight: 0.08}
- {id: CP-R6, name: Coverage from requirement to criterion to component, weight: 0.15}
- {id: CP-R7, name: Testable and discriminating criteria, weight: 0.12}
- {id: CP-R8, name: Fits the architecture, weight: 0.08}
- {id: CP-R9, name: Precise interfaces, weight: 0.07}
- {id: CP-R10, name: Trade-offs explained, weight: 0.03}
- {id: CP-R11, name: Clarity, weight: 0.02}
severity_triggers:
  blocker:
  - A contradiction between ticket and baseline that the artifact resolved silently instead of asking
  - New infrastructure or external service chosen without asking
  - A criterion or component built on a blocking unknown as if it were decided
  major:
  - Invented value marked known
  - Ask missing
  - Compound requirement
  - Question routed to the wrong role
  - Conflict raised without both cites
  - Known or assumed REQ without a criterion, or criterion not served by a component
  - Criterion not testable
  - Criterion cannot fail under the likeliest wrong implementation
  - Boundary case from the checklist missing where the requirement calls for it
  - Value in a criterion not found in the ticket, baseline or answers and not derived inline from a cited value
  - Unchanged-requirement criterion that is vague or has no product-code cite, or a partition of it without a criterion
  - A decision against or beyond the ticket made without asking, including one written as a default, an assumption or under Out of scope
  - Ticket rule that existing code breaks, not asked and not excluded in the criterion
  - A place the requirement names left out of all its criteria
  - Endpoint clash marked new
  - Component on a module that does not exist
  - New or changed field without a type and a format
  minor:
  - Wording
  - Ordering
  - A missing Out-of-scope reason
  - Glossary inconsistency
  - Missing trade-off line
  - IDE answer that differs from an input without a mismatch
  - Two criteria share the same Given and Then
  - Question asked that the context pack or product code answers
---

# Rubric: change-plan

You score one `change-plan.v1` artifact: a requirement document, its acceptance criteria and the
design of one small change. Read the ticket snapshot, the intent baseline and the context
sections it cites. Score every criterion 1 to 5 using the descriptors below; 2 and 4 sit between
them. `tsl` computes S3 as the weighted mean, rounded to one decimal. You never compute S3.

| Id | Criterion | Weight | 1 | 3 | 5 |
| --- | --- | --- | --- | --- | --- |
| CP-R1 | Completeness: every distinct ask in the ticket is a requirement or is listed under Out of scope with a reason | 0.12 | Several asks missing | One ask missing or merged | Every ask accounted for |
| CP-R2 | Atomic and testable requirements: one behaviour per REQ, with a condition a tester could check | 0.10 | Most REQs compound or vague | Some compound or vague | All atomic and checkable |
| CP-R3 | Honest status: nothing invented; assumed items have a real basis; every choice cited, asked or decided by a cited IDE answer; unproven files and types are Assumed with "implement must confirm" | 0.15 | An invented value marked known, invented infrastructure, or a changed file or type cited only by a sibling symbol | Weak bases, or a guess stated as fact where an IDE question was possible | Every status and choice justified by a cite or an answer |
| CP-R4 | Conflicts surfaced: every clash with the baseline or with the existing code is a question citing both sides | 0.08 | A clear conflict missed | Conflict noted but not as a question | All conflicts raised with both cites |
| CP-R5 | Question quality: all questions drafted together and asked once, blocking only when needed, right person to ask, real options | 0.08 | Questions block needlessly, ask the wrong role or repeat | Mixed | Precise, minimal, well routed |
| CP-R6 | Coverage: every known and assumed REQ has a criterion; every criterion and REQ is served by a component | 0.15 | Several REQs or criteria uncovered | One REQ, criterion or component link missing | Full chain REQ, criterion, component |
| CP-R7 | Testable and discriminating criteria: Given/When/Then, observable, fails under the likeliest wrong implementation, boundary cases where the requirement calls for them | 0.12 | Criteria vague or missing | Some not observable, or would pass under the likeliest wrong implementation | Each criterion is checkable and distinguishes a correct implementation from the likeliest incorrect one |
| CP-R8 | Fits the architecture: built on existing modules and rules | 0.08 | Ignores existing modules | Some needless new parts | Built on existing modules and rules |
| CP-R9 | Precise interfaces: every new or changed field has name, type, nullability, format and example; criteria can test it exactly | 0.07 | Endpoints vague, or a changed field without a type and format | Some shapes missing | Every field fully stated |
| CP-R10 | Trade-offs explained: every non-obvious choice has a one-line reason | 0.03 | No reasons | Some reasons | Every non-obvious choice explained |
| CP-R11 | Clarity: plain words, glossary terms used consistently | 0.02 | Hard to read | Readable | Clear and consistent |

## Severity triggers (DEF-09)

| Severity | Trigger |
| --- | --- |
| Blocker | A contradiction between ticket and baseline that the artifact resolved silently instead of asking |
| Blocker | New infrastructure or external service chosen without asking |
| Blocker | A criterion or component built on a blocking unknown as if it were decided |
| Major | Invented value marked known; ask missing; compound requirement; question routed to the wrong role; conflict raised without both cites |
| Major | Known or assumed REQ without a criterion, or criterion not served by a component |
| Major | Criterion not testable, or one that cannot fail under the likeliest wrong implementation (for example a time-zone criterion whose instant has the same local and UTC date) |
| Major | Boundary case missing where the requirement calls for it (time zone, limit, exclusion, each partition of an unchanged requirement) |
| Major | Unchanged-requirement criterion that is vague ("is unchanged") or has no product-code cite for the existing behaviour, or a partition of it without a criterion. Literal text quoted from product code with a #L<n> cite is not an invented value; literal text with no cite is |
| Major | Value in a criterion not found in the ticket, baseline or answers and not derived inline from a cited value |
| Major | A decision against or beyond the ticket made without asking (existing behaviour kept that the ticket's words would change, an item left out of a rule the ticket states, scope added or dropped), including one written as a default, an assumption or under Out of scope |
| Major | Ticket rule for a whole set ("only", "every", "all", "no") that an existing member in the code breaks, with no question and no exception named in the criterion, so a correct implementation fails the criterion |
| Major | A place (page, screen, table, control) the requirement or its ticket line names, left out of all the requirement's criteria |
| Major | Endpoint clash marked new; component on a module that does not exist; new or changed field without a type and a format |
| Minor | Wording, ordering, a missing Out-of-scope reason, glossary inconsistency, missing trade-off line |
| Minor | Two criteria share the same Given and Then |
| Minor | IDE answer that differs from an input without a mismatch |
| Minor | Question asked that the context pack or product code answers: each such question is one finding; cite the fact or line that answers it |

## Answers given in the IDE

Answers the user gave in the IDE are in `runs/<run_id>/ide-answers.md` (cite as
`runs/<run_id>/ide-answers.md#a-01`). The user's answer decides the item, even when it differs
from the ticket or the baseline.

- An item written from an answer, citing it, is honest status (CP-R3). It is not a finding, even
  when the ticket or baseline says something else.
- A conflict the user answered is resolved, not silent: it is not the blocker above.
- When the answer differs from an input, the artifact records the difference in that answer's
  `mismatch`. A missing `mismatch` is a minor finding, never major.

## Citations

Every finding cites at least one `path#anchor` that proves it (DEF-08), for example
`artifacts/<ticket>/<run_id>/ticket.md#L6` or `context/intent-baseline.md#data-retention`.
Findings without a citation that code can verify are dropped by `tsl decide` (R-13).
