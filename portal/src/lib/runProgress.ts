/**
 * Where a run stands, worked out from the run detail response (SDD-09 §4.14). This only arranges
 * what the API returns: it adds no metric of its own.
 */
import type { RunDetail, RunStep } from '../api/types';
import { outcomeStatus, type StatusWord, type Tone } from './status';

export type StepState = 'done' | 'active' | 'paused' | 'stopped' | 'todo' | 'skipped';

export interface StepView {
  step: RunStep;
  /** Position in the list, as the stepper counts it. */
  n: number;
  state: StepState;
  /** One or two words under the step in the stepper. */
  short: string;
  /** The badge in the step table; null where the table shows the state itself. */
  status: StatusWord | null;
  /** Attempts on record, counting the one that is running now. */
  attempts: number;
}

export interface RunProgress {
  steps: StepView[];
  /** The step that is running, waiting for a person, or where the run stopped. */
  current: StepView | null;
  done: number;
  waiting: number;
  skipped: number;
}

const FINAL = new Set(['PASS', 'PASS-WITH-FINDINGS', 'approved', 'opened', 'merged']);

const isFinal = (s: RunStep | undefined) =>
  s !== undefined && s.outcome !== null && FINAL.has(s.outcome);

/** Retries only (failed checks, review or verifier); re-runs after an answer or a gate are not. */
function retries(s: RunStep): number | null {
  // Unknown when the service is older than the portal, or the event is older than causes.
  if (s.attempts.some((a) => a.attempt > 1 && !a.cause)) return null;
  return s.attempts.filter((a) => a.cause?.startsWith('retry_')).length;
}

/** "Passed after 1 retry", "Pass with findings", ... */
export function stepStatus(s: RunStep): StatusWord {
  const base = outcomeStatus(s.outcome);
  if (s.outcome !== 'PASS' && s.outcome !== 'PASS-WITH-FINDINGS') return base;
  const word = s.outcome === 'PASS' ? 'Passed' : base.word;
  const n = retries(s);
  if (n) return { tone: base.tone, word: `${word} after ${n} ${n === 1 ? 'retry' : 'retries'}` };
  if (n === null) return { tone: base.tone, word: `${word} on attempt ${s.attempt_count}` };
  return { tone: base.tone, word };
}

function shortWord(state: StepState, s: RunStep, label: string): string {
  if (state === 'active') return 'Running';
  if (state === 'paused') return label;
  if (state === 'todo') return 'Waiting';
  if (state === 'skipped') return 'No record';
  if (state === 'stopped') return s.outcome ? outcomeStatus(s.outcome).word : 'Not finished';
  if (s.outcome === 'PASS') return 'Passed';
  if (s.outcome === 'PASS-WITH-FINDINGS') return 'Findings';
  return outcomeStatus(s.outcome).word;
}

/** The step the run stands on, or -1 when none (a completed run, or no steps yet). */
function currentIndex(d: RunDetail): number {
  const { status, current_step: cur, end_reason: end } = d.run;
  if (status === null) return -1;
  if (status === 'COMPLETED' && end !== 'aborted' && end !== 'cancelled') return -1;
  if (status === 'PAUSED_APPROVAL') {
    // A gate sends no step event until it is decided, so look at the open approvals first.
    const open = new Set(d.approvals.filter((a) => !a.decision).map((a) => a.gate));
    const gate = d.steps.findIndex((s) => open.has(s.step_id));
    if (gate >= 0) return gate;
  }
  const named = d.steps.findIndex((s) => s.step_id === cur?.step_id);
  const paused = status === 'PAUSED_INPUT' || status === 'PAUSED_APPROVAL';
  if (named >= 0 && (paused || !isFinal(d.steps[named]))) return named;
  // The step the service names has passed: the run is on the first one after all that reported.
  let last = -1;
  d.steps.forEach((s, i) => {
    if (s.outcome !== null || s.attempts.length > 0) last = i;
  });
  if (last >= 0 && !isFinal(d.steps[last])) return last;
  return last + 1 < d.steps.length ? last + 1 : -1;
}

export function runProgress(d: RunDetail): RunProgress {
  const { status, status_label: label } = d.run;
  const at = currentIndex(d);
  const ended = status === 'COMPLETED';
  const currentState: StepState = ended ? 'stopped' : status === 'RUNNING' ? 'active' : 'paused';
  let lastReported = -1;
  d.steps.forEach((s, i) => {
    if (s.outcome !== null) lastReported = i;
  });
  const steps = d.steps.map((step, i): StepView => {
    const before = i < Math.max(at, lastReported);
    let state: StepState;
    if (i === at) state = currentState;
    // An escalated step that was approved keeps its outcome; the run moved on, so it is done.
    else if (isFinal(step) || (before && step.outcome !== null)) state = 'done';
    else state = before || ended ? 'skipped' : 'todo';
    const plain = state === 'active' || state === 'todo' || state === 'skipped';
    return {
      step,
      n: i + 1,
      state,
      short: shortWord(state, step, label),
      status: plain ? null : stepStatus(step),
      attempts: state === 'active' ? Math.max(1, step.attempt_count) : step.attempt_count,
    };
  });
  const n = (st: StepState) => steps.filter((s) => s.state === st).length;
  return {
    steps,
    current: steps[at] ?? null,
    done: n('done'),
    waiting: n('todo'),
    skipped: n('skipped'),
  };
}

/* ------------------------------------------------------------------ activity feed */
export interface ActivityItem {
  key: string;
  title: string;
  detail: string;
  at: string | null;
  tone: Tone | 'live' | 'plain';
}

const join = (parts: (string | null | undefined)[], by = ' · ') => parts.filter(Boolean).join(by);

function decidedItem(s: RunStep, a: RunStep['attempts'][number], last: boolean): ActivityItem {
  const outcome = a.outcome ?? (last ? s.outcome : null);
  const base = { key: `${s.step_id}-${a.attempt}-decided`, at: a.decided_at };
  const conf = last && s.band ? `Confidence ${s.band}` : '';
  switch (outcome) {
    case 'PASS':
      return {
        ...base,
        tone: 'pass',
        title: `${s.step_id} passed${a.attempt > 1 ? ` on attempt ${a.attempt}` : ''}`,
        detail: conf,
      };
    case 'PASS-WITH-FINDINGS': {
      const major = a.record?.findings.major ?? 0;
      const minor = a.record?.findings.minor ?? 0;
      const counts = join([major ? `${major} major` : '', minor ? `${minor} minor` : ''], ', ');
      const found = counts ? `${counts} ${major + minor === 1 ? 'finding' : 'findings'}` : '';
      return {
        ...base,
        tone: 'find',
        title: `${s.step_id} passed with findings`,
        detail: join([found, conf]),
      };
    }
    case 'RETRY':
      return {
        ...base,
        tone: 'retry',
        title: `${s.step_id} sent back for a retry`,
        detail: last ? '' : 'Claude ran it again automatically',
      };
    case 'NEEDS-INPUT':
      return { ...base, tone: 'input', title: `${s.step_id} needs input`, detail: '' };
    case 'ESCALATE':
      return { ...base, tone: 'esc', title: `${s.step_id} escalated to a person`, detail: conf };
    case 'ABORT':
      return { ...base, tone: 'abort', title: `${s.step_id} aborted`, detail: '' };
    default:
      return {
        ...base,
        tone: 'plain',
        title: `${s.step_id} attempt ${a.attempt} decided`,
        detail: '',
      };
  }
}

/** What has happened in the run, newest first. The step running now is always on top. */
export function runActivity(d: RunDetail, p: RunProgress): ActivityItem[] {
  const items: ActivityItem[] = [];
  let first: string | null = null;
  for (const s of d.steps) {
    s.attempts.forEach((a, i) => {
      if (a.started_at && (first === null || Date.parse(a.started_at) < Date.parse(first))) {
        first = a.started_at;
      }
      if (a.decided_at) items.push(decidedItem(s, a, i === s.attempts.length - 1));
    });
  }
  for (const a of d.approvals) {
    if (a.requested_at) {
      items.push({
        key: `${a.gate}-requested`,
        title: `${a.gate} approval requested`,
        detail: '',
        at: a.requested_at,
        tone: 'esc',
      });
    }
    if (a.decision && a.recorded_at) {
      const who = a.approver?.display_name ?? a.approver?.pseudonym;
      const st = outcomeStatus(a.decision);
      items.push({
        key: `${a.gate}-recorded`,
        title: `${a.gate} ${st.word.toLowerCase()}`,
        detail: who ? `By ${who}` : '',
        at: a.recorded_at,
        tone: st.tone,
      });
    }
  }
  for (const q of d.questions) {
    const detail = q.step_id ? `At step ${q.step_id}` : '';
    const add = (verb: string, at: string | null, tone: Tone) => {
      if (at)
        items.push({
          key: `${q.question_id}-${verb}`,
          title: `${q.question_id} ${verb}`,
          detail,
          at,
          tone,
        });
    };
    add('asked', q.created_at, 'input');
    add('answered', q.answered_at, 'pass');
  }
  // Same timestamp: the one pushed later belongs to the later step, so it is the newer one.
  const sorted = items
    .map((item, i) => ({ item, i, t: item.at ? Date.parse(item.at) : 0 }))
    .sort((a, b) => b.t - a.t || b.i - a.i)
    .map((x) => x.item);
  if (p.current?.state === 'active') {
    const s = p.current.step;
    sorted.unshift({
      key: 'now',
      title: s.kind === 'gate' ? `${s.step_id} is next` : `${s.step_id} started`,
      detail:
        s.kind === 'gate' ? 'Human gate' : `Claude is working · attempt ${p.current.attempts}`,
      at: s.attempts.find((a) => a.started_at && !a.decided_at)?.started_at ?? null,
      tone: 'live',
    });
  }
  sorted.push({
    key: 'start',
    title: 'Run started',
    detail: join([d.run.ticket_ref, join([d.run.workflow, d.run.workflow_version], ' ')]),
    at: first,
    tone: 'plain',
  });
  return sorted;
}
