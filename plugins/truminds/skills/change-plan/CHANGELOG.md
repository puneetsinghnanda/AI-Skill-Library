# Changelog: change-plan

## 1.1.0
- Status `pilot` (17 Dec 2026), promoted without a signed eval result: `tsl eval run` cannot
  score this eval set yet (assertions with `&&`, `length()` or `contains()` are rejected by the
  path parser, and the H5 checks read `context/generated/*.json`,
  which eval work folders do not hold). Sign an eval result for this version before promotion to `production`
  (SDD-01 §7.1).
- New optional input `conventions` (context/conventions.md): the brief already listed the
  `conventions` section, but the file was not a declared input, so the H4 value check rejected a
  value taken from it (E-CHK-01, for example "20 per page"). Reading list and value check now agree.
- Rule 11: an "unchanged" criterion lists the requirement's partitions first, then one concrete AC
  each, citing the product file and line for the existing behaviour (<repo>:<path>#L<n>); no vague
  "unchanged" and no uncited screen text. Rubric Major trigger updated so writer and reviewer judge
  the same way. H4's value check now also searches the product lines an item cites as
  <repo>:<path>#L<n> (on the AC or on a REQ it traces to, string or {ref, quote} cites), read at
  the pinned commit like the citation check, so a value quoted from the cited code is not an
  invented value.
- MINOR: new optional input; same output schema.
- Known gap: no eval case covers rule 11 yet. It needs a fixture with product code (an
  "unchanged" requirement whose existing behaviour is cited from the product); left for the
  signed-eval work.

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
