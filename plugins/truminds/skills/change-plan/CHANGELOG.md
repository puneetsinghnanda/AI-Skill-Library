# Changelog: change-plan

## 1.0.0
- New skill: one planning step for small changes (brownfield-small), replacing the three steps
  requirement-review, story-split and design in that workflow. Those skills are unchanged and
  still serve the other workflows.
- Output change-plan.v1: the requirement document in the exact intent.v1 form, Given/When/Then
  acceptance criteria (AC-n, each with the REQ ids it checks), and the design (components and
  endpoints with fields), each item citing the REQ and AC ids it serves.
- Questions: this is the only step that asks the engineer. Look before you ask, draft all
  questions across requirements, criteria and design, then ask once in as few AskUserQuestion
  calls as possible (at most 4 per call). Answers are recorded as A-nn as before.
- Checks: RR-C01..C13, the AC format and id checks, design modules-exist, endpoints-no-clash and
  contract-stated are ported; RR-C13 and DS-C02 are one answers.logged check; new trace checks
  (every known or assumed REQ has an AC; every REQ and AC is served by a component).
- Rubric: one merged rubric of 11 criteria, weights sum to 1.0.
- Review fixes: the schema allows empty `acceptance_criteria` and `components` (every REQ unknown,
  SKILL.md rule 10, EC-05); hint check change-plan.status-values ported from story-split (its `when`
  reads the plan's own requirements); eval cases EC-11 (endpoint clash) and EC-12 (criteria need a
  mix of statuses).
- A term not in the glossary gets a proposed definition and a follow-up for the context owner, not an unknown or a question (EC-09 updated).
- Status draft: needs a signed eval result before any status change (SKL-V13).
