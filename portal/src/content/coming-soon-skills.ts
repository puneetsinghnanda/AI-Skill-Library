/**
 * Coming-soon skills (docs/product/coming-soon-skills.md §2). Static, reviewed content: none of
 * these is built, so none comes from the catalogue API or has a detail page. When a skill is built,
 * delete its entry here; `coming-soon-skills.test.ts` fails while an id is also a skill folder in
 * plugins/truminds/skills.
 */
export type ComingSoonRole =
  | 'business-analyst'
  | 'solution-architect'
  | 'developer'
  | 'qa-engineer'
  | 'security'
  | 'devops'
  | 'ux-designer'
  | 'delivery-manager';

export type ComingSoonPhase = 'requirements' | 'design' | 'build' | 'test' | 'operate';

export interface ComingSoonSkill {
  id: string;
  title: string;
  agent_role: ComingSoonRole;
  phase: ComingSoonPhase;
  summary: string;
  /** The planned output artifact. */
  output: string;
}

const s = (
  id: string,
  title: string,
  agent_role: ComingSoonRole,
  phase: ComingSoonPhase,
  summary: string,
  output: string,
): ComingSoonSkill => ({ id, title, agent_role, phase, summary, output });

export const COMING_SOON_SKILLS: readonly ComingSoonSkill[] = [
  // Business Analyst
  s(
    'acceptance-criteria-review',
    'Acceptance criteria review',
    'business-analyst',
    'requirements',
    'Checks each Given/When/Then for testability, gaps and conflicts.',
    'ac-review.v1',
  ),
  s(
    'clarification-questions',
    'Clarification questions',
    'business-analyst',
    'requirements',
    'Turns unknown and assumed items into a short question list per stakeholder.',
    'clarifications.v1',
  ),
  s(
    'glossary-update',
    'Glossary update',
    'business-analyst',
    'requirements',
    'Proposes the new and changed glossary terms a ticket introduces.',
    'glossary-diff.v1',
  ),
  s(
    'business-rule-extraction',
    'Business rule extraction',
    'business-analyst',
    'requirements',
    'Lists the business rules found in code and the context pack, each with its source.',
    'business-rules.v1',
  ),
  s(
    'backlog-refinement',
    'Backlog refinement',
    'business-analyst',
    'requirements',
    'Groups, de-duplicates and orders tickets, and flags the ones that are not ready.',
    'backlog.v1',
  ),
  s(
    'traceability-matrix',
    'Traceability matrix',
    'business-analyst',
    'test',
    'Links each requirement to its stories, tests and results, and lists the gaps.',
    'traceability.v1',
  ),
  s(
    'release-notes',
    'Release notes',
    'business-analyst',
    'operate',
    'Writes user-facing release notes from the merged change and its stories.',
    'release-notes.v1',
  ),
  // Solution Architect
  s(
    'architecture-decision-record',
    'Architecture decision record',
    'solution-architect',
    'design',
    'Writes an ADR, with the options considered, for each significant design choice.',
    'adr.v1',
  ),
  s(
    'api-contract-design',
    'API contract design',
    'solution-architect',
    'design',
    'Drafts the OpenAPI contract for the new and changed endpoints in a design.',
    'api-contract.v1',
  ),
  s(
    'data-model-design',
    'Data model design',
    'solution-architect',
    'design',
    'Designs table and entity changes with keys, constraints and indexes.',
    'data-model.v1',
  ),
  s(
    'migration-plan',
    'Migration plan',
    'solution-architect',
    'design',
    'Plans the schema and data migration with order, backfill and rollback.',
    'migration-plan.v1',
  ),
  s(
    'nfr-review',
    'Non-functional requirements review',
    'solution-architect',
    'design',
    'Checks a design against performance, availability, scale and cost targets.',
    'nfr-review.v1',
  ),
  s(
    'tech-debt-assessment',
    'Tech debt assessment',
    'solution-architect',
    'design',
    'Ranks technical debt by risk and effort, with cited evidence.',
    'tech-debt.v1',
  ),
  s(
    'dependency-upgrade-plan',
    'Dependency upgrade plan',
    'solution-architect',
    'design',
    'Plans a framework or library upgrade: breaking changes, order and risk.',
    'upgrade-plan.v1',
  ),
  // Developer
  s(
    'code-review',
    'Code review',
    'developer',
    'build',
    'Reviews a diff for correctness, readability and conventions, citing lines.',
    'code-review.v1',
  ),
  s(
    'root-cause-analysis',
    'Root cause analysis',
    'developer',
    'operate',
    'Traces a triaged defect to the faulty code path and explains why it fails.',
    'rca.v1',
  ),
  s(
    'regression-test',
    'Regression test',
    'developer',
    'build',
    'Writes a failing test that reproduces the defect before the fix.',
    'regression-test.v1',
  ),
  s(
    'pr-description',
    'Pull request description',
    'developer',
    'build',
    'Writes the PR title and body from the change, stories and test results.',
    'pr-description.v1',
  ),
  s(
    'refactor-plan',
    'Refactor plan',
    'developer',
    'design',
    'Plans a safe refactor in small steps, each one with tests.',
    'refactor-plan.v1',
  ),
  s(
    'dependency-upgrade',
    'Dependency upgrade',
    'developer',
    'build',
    'Carries out an approved upgrade plan inside the change limits.',
    'change.v1',
  ),
  s(
    'performance-profiling',
    'Performance profiling',
    'developer',
    'operate',
    'Reads profiler or APM output and ranks the hot spots, with code references.',
    'perf-profile.v1',
  ),
  // QA Engineer
  s(
    'test-data-design',
    'Test data design',
    'qa-engineer',
    'test',
    'Designs synthetic test data sets, with edge values, for each planned test.',
    'test-data.v1',
  ),
  s(
    'exploratory-test-charter',
    'Exploratory test charters',
    'qa-engineer',
    'test',
    'Writes timeboxed exploratory charters for the risky areas of a set of stories.',
    'test-charters.v1',
  ),
  s(
    'regression-suite-selection',
    'Regression suite selection',
    'qa-engineer',
    'test',
    'Picks the existing tests a diff affects, and says why each one was picked.',
    'test-selection.v1',
  ),
  s(
    'api-test-generation',
    'API test generation',
    'qa-engineer',
    'test',
    'Generates contract and negative tests from an API contract.',
    'test-result.v1',
  ),
  s(
    'flaky-test-analysis',
    'Flaky test analysis',
    'qa-engineer',
    'test',
    'Finds flaky tests in CI history and gives the probable cause of each.',
    'flaky-tests.v1',
  ),
  s(
    'performance-test-plan',
    'Performance test plan',
    'qa-engineer',
    'test',
    'Turns NFR targets into load, soak and spike scenarios with pass thresholds.',
    'perf-test-plan.v1',
  ),
  s(
    'test-result-summary',
    'Test result summary',
    'qa-engineer',
    'test',
    'Summarises results against the acceptance criteria with a readiness verdict.',
    'test-summary.v1',
  ),
  // Security
  s(
    'dependency-vulnerability-review',
    'Dependency vulnerability review',
    'security',
    'build',
    'Triages SCA findings by reachability and exploitability, with the fix version.',
    'vuln-review.v1',
  ),
  s(
    'privacy-impact-assessment',
    'Privacy impact assessment',
    'security',
    'design',
    'Maps personal data flows in a design and lists privacy risks and controls.',
    'pia.v1',
  ),
  s(
    'auth-review',
    'Authentication and authorisation review',
    'security',
    'build',
    'Checks authn and authz rules in the design and the code for gaps and bypasses.',
    'auth-review.v1',
  ),
  s(
    'iac-security-review',
    'Infrastructure-as-code security review',
    'security',
    'operate',
    'Finds misconfigurations in Terraform, Kubernetes and cloud templates.',
    'iac-review.v1',
  ),
  s(
    'security-test-cases',
    'Security test cases',
    'security',
    'test',
    'Turns each STRIDE threat into abuse cases and security tests.',
    'security-tests.v1',
  ),
  s(
    'pentest-finding-triage',
    'Pentest finding triage',
    'security',
    'operate',
    'Checks pentest findings against the code, rates them and drafts fix tickets.',
    'pentest-triage.v1',
  ),
  s(
    'compliance-control-mapping',
    'Compliance control mapping',
    'security',
    'operate',
    'Maps SOC 2 and ISO 27001 controls to evidence in the repos and run records.',
    'compliance-map.v1',
  ),
  // DevOps
  s(
    'release-readiness',
    'Release readiness',
    'devops',
    'operate',
    'Runs a go/no-go checklist over tests, security review, approvals and rollback.',
    'release-readiness.v1',
  ),
  s(
    'rollback-plan',
    'Rollback plan',
    'devops',
    'operate',
    'Writes the rollback steps and triggers for a change, including data.',
    'rollback-plan.v1',
  ),
  s(
    'observability-review',
    'Observability review',
    'devops',
    'design',
    'Checks that changed components have logs, metrics, traces and alerts.',
    'observability.v1',
  ),
  s(
    'runbook-authoring',
    'Runbook authoring',
    'devops',
    'operate',
    'Writes or updates the runbook for new and changed components.',
    'runbook.v1',
  ),
  s(
    'ci-pipeline-authoring',
    'CI pipeline authoring',
    'devops',
    'build',
    'Writes or fixes CI configuration to address pipeline review findings.',
    'change.v1',
  ),
  s(
    'incident-postmortem',
    'Incident postmortem',
    'devops',
    'operate',
    'Builds the timeline, impact, causes and actions from logs and notes.',
    'postmortem.v1',
  ),
  s(
    'cloud-cost-review',
    'Cloud cost review',
    'devops',
    'operate',
    'Finds cost waste in IaC and billing exports and ranks savings by effort.',
    'cost-review.v1',
  ),
  // UX Designer
  s(
    'ux-copy-review',
    'UX copy review',
    'ux-designer',
    'design',
    'Reviews labels, errors and empty states for clarity, tone and consistency.',
    'ux-copy.v1',
  ),
  s(
    'design-system-conformance',
    'Design system conformance',
    'ux-designer',
    'design',
    'Flags components and tokens that do not follow the design system.',
    'ds-conformance.v1',
  ),
  s(
    'usability-heuristic-review',
    'Usability heuristic review',
    'ux-designer',
    'design',
    "Scores screens against Nielsen's 10 heuristics, citing design node ids.",
    'heuristics.v1',
  ),
  s(
    'design-to-code-check',
    'Design-to-code check',
    'ux-designer',
    'test',
    'Compares built screens with the Figma design and lists visual drift.',
    'design-drift.v1',
  ),
  // Delivery Manager
  s(
    'sprint-planning',
    'Sprint planning',
    'delivery-manager',
    'requirements',
    'Fits sized stories into sprints within capacity and their dependencies.',
    'sprint-plan.v1',
  ),
  s(
    'risk-register',
    'Risk register',
    'delivery-manager',
    'operate',
    'Collects delivery, technical and security risks from runs, with owners.',
    'risk-register.v1',
  ),
  s(
    'stakeholder-update',
    'Stakeholder update',
    'delivery-manager',
    'operate',
    'Turns a status report into a plain-language update for business readers.',
    'stakeholder-update.v1',
  ),
  s(
    'retrospective-insights',
    'Retrospective insights',
    'delivery-manager',
    'operate',
    'Finds patterns in run outcomes over a period: retries, escalations, slow steps.',
    'retro.v1',
  ),
];

/**
 * True when the skill is in the role (or no role is set) and the whole query, lowercased, appears in
 * its id, title, summary, role label, phase or output. Same rule as the catalogue API
 * (services/insights/app/api/v1/read/catalogue.py), so live and coming-soon results agree.
 */
export function matchesComingSoon(
  skill: ComingSoonSkill,
  query: string,
  role: string,
  roleLabel = '',
): boolean {
  if (role && skill.agent_role !== role) return false;
  const needle = query.toLowerCase();
  if (!needle) return true;
  const hay = [skill.id, skill.title, skill.summary, roleLabel, skill.phase, skill.output]
    .join(' ')
    .toLowerCase();
  return hay.includes(needle);
}
