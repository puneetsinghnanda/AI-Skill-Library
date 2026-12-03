/**
 * The check record of a run step (SDD-09 §4.14) and the dialog that shows it (redesign spec §7.5).
 * The fields are the ones the old side "Check record" card showed, from the run detail response the
 * page already holds; Previous/Next only change which loaded step is shown (no fetch).
 */
import { useEffect, useId, useRef, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import type { CheckRecord, RunStep, SignalValue } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { SIGNAL_LABELS, signalLabel } from '../../content/labels';
import { compactTokens, minutes } from '../../lib/format';
import { stepStatus } from '../../lib/runProgress';
import { bandStatus } from '../../lib/status';

export function signalText(code: string, v: SignalValue | undefined): string {
  if (v === undefined || v === null) return '—';
  if (typeof v === 'object') {
    const lines = v.lines ?? 0;
    const files = v.files ?? 0;
    const base = lines === 0 && files === 0 ? 'no code change' : `${lines} lines, ${files} files`;
    return v.sensitive ? `${base}, sensitive paths` : base;
  }
  if (typeof v === 'number' && code === 'S1') return v.toFixed(2);
  return String(v);
}

/** One step's metrics over its attempts (D1); null when no attempt carries any. */
export function stepTotals(step: RunStep) {
  // `!= null`: an attempt from a service older than the portal has no `metrics` key at all.
  const measured = step.attempts.filter((a) => a.metrics !== null && a.metrics !== undefined);
  if (!measured.length) return null;
  const sum = (f: (a: RunStep['attempts'][number]) => number | null | undefined) =>
    measured.reduce((n, a) => n + (f(a) ?? 0), 0);
  const counted = measured.filter((a) => a.metrics?.tokens).length;
  const tok = counted > 0;
  return {
    measured: measured.length,
    counted,
    aiMs: sum((a) => a.duration_ms),
    waitMs: sum((a) => a.metrics?.wait_s) * 1000,
    tokens: tok
      ? {
          calls: sum((a) => a.metrics?.tokens?.calls),
          subagent: sum((a) => a.metrics?.tokens?.subagent_calls),
          input: sum((a) => a.metrics?.tokens?.input),
          output: sum((a) => a.metrics?.tokens?.output),
          cacheRead: sum((a) => a.metrics?.tokens?.cache_read),
        }
      : null,
  };
}

export function lastRecord(step: RunStep): CheckRecord | null {
  for (let i = step.attempts.length - 1; i >= 0; i--) {
    const r = step.attempts[i]?.record;
    if (r) return r;
  }
  return null;
}

/** The selected step's run metrics over all its attempts (D1). */
export function StepMetricsPanel({ step }: { step: RunStep }) {
  const m = stepTotals(step);
  if (!m) return null;
  const all = step.attempts.length;
  return (
    <div className="record-metrics">
      <h3 className="record-sub">
        Metrics · {m.measured === all ? '' : `${m.measured} of `}
        {all} {all === 1 ? 'attempt' : 'attempts'}
      </h3>
      <dl className="kv-rows m-0">
        <div>
          <dt>AI time</dt>
          <dd>{minutes(m.aiMs)}</dd>
        </div>
        <div>
          <dt>Engineer wait</dt>
          <dd>{minutes(m.waitMs)}</dd>
        </div>
        {m.tokens ? (
          <>
            <div>
              <dt>Model calls</dt>
              <dd>
                {m.tokens.calls} ({m.tokens.subagent} by subagents)
              </dd>
            </div>
            <div>
              <dt>Uncached input · out</dt>
              <dd>
                {compactTokens(m.tokens.input)} · {compactTokens(m.tokens.output)}
              </dd>
            </div>
            <div>
              <dt>Cache read</dt>
              <dd>{compactTokens(m.tokens.cacheRead)}</dd>
            </div>
          </>
        ) : null}
      </dl>
      {m.tokens ? null : (
        <p className="m-0 xsmall text-2">No token counts: no Claude Code transcript was found.</p>
      )}
      {m.tokens && m.counted < m.measured ? (
        <p className="m-0 xsmall text-2">
          Tokens counted on {m.counted} of {m.measured} attempts (no transcript on the others).
        </p>
      ) : null}
    </div>
  );
}

function shortKey(k: string): string {
  return k.length > 14 ? `${k.slice(0, 12)}…` : k;
}

function RecordBody({ step }: { step: RunStep }) {
  const rec = lastRecord(step);
  if (!rec) return <p className="body text-2 m-0">This step has no check record yet.</p>;
  const st = stepStatus(step);
  const band = bandStatus(step.band);
  const m = stepTotals(step);
  const gatesOk = rec.gate_failures.length === 0;
  const sev: [string, number | null][] = [
    ['Blocker', rec.findings.blocker],
    ['Major', rec.findings.major],
    ['Minor', rec.findings.minor],
  ];
  return (
    <div className="record-cols">
      <div className="stack gap-14 min-w-0">
        <div className="row gap-8">
          <StatusBadge status={st} />
          {band ? <StatusBadge status={{ ...band, word: `${band.word} confidence` }} /> : null}
          <StatusBadge
            status={
              gatesOk
                ? { tone: 'pass', word: 'Hard gates passed' }
                : { tone: 'abort', word: `Hard gates failed: ${rec.gate_failures.join(', ')}` }
            }
          />
        </div>
        <p className="m-0 small text-2 record-decided">
          Decided by <span className="mono">{rec.decided_by ?? 'tsl'}</span> · signed with{' '}
          {rec.key_id ? (
            <span className="mono" title={rec.key_id}>
              {shortKey(rec.key_id)}
            </span>
          ) : (
            'key unknown'
          )}{' '}
          · {step.attempt_count} {step.attempt_count === 1 ? 'attempt' : 'attempts'}
          {m ? ` · ${minutes(m.aiMs)}` : ''}
        </p>
        <ul className="plain-list severity-tiles" aria-label="Findings">
          {sev.map(([label, n]) => (
            <li key={label} className={`severity-tile ${n ? label.toLowerCase() : ''}`.trim()}>
              <span className="severity-label">{label}</span>
              <span className="severity-n">{n ?? 0}</span>
            </li>
          ))}
        </ul>
        <p className="m-0 xsmall text-2">
          Findings: {rec.findings.blocker ?? 0} blocker, {rec.findings.major ?? 0} major,{' '}
          {rec.findings.minor ?? 0} minor.
          {rec.caps.length ? ` Caps: ${rec.caps.join(', ')}.` : ''}
        </p>
        {rec.reasons.length ? (
          <p className="m-0 xsmall text-2">
            Reasons: {rec.reasons.map((r) => `${r.label} (${r.code})`).join(', ')}
          </p>
        ) : null}
        <p className="m-0 xsmall text-2">
          Findings dropped by code (no valid citation):{' '}
          {rec.findings_dropped.length ? rec.findings_dropped.join(', ') : 'none'}
          {rec.ci_verified === null
            ? ''
            : rec.ci_verified
              ? ' · CI re-check passed'
              : ' · CI re-check failed'}
        </p>
      </div>
      <div className="stack gap-14 min-w-0">
        <div>
          <h3 className="record-sub">Confidence signals</h3>
          <dl className="kv-rows m-0">
            {Object.keys(SIGNAL_LABELS).map((code) => (
              <div key={code}>
                <dt>{signalLabel(code)}</dt>
                <dd>{signalText(code, rec.signals?.[code])}</dd>
              </div>
            ))}
          </dl>
        </div>
        <StepMetricsPanel step={step} />
      </div>
    </div>
  );
}

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Check record dialog (spec §7.5). Modal: focus trap, Esc and the close button close it and focus
 * returns to the View control that opened it; the rest of the page is inert while it is open.
 * Previous/Next (and the arrow keys) move between the steps that have a record.
 */
export function RecordDialog({
  steps,
  stepId,
  position,
  total,
  onSelect,
  onClose,
  returnFocus,
}: {
  /** Steps with a check record, in run order. */
  steps: RunStep[];
  stepId: string;
  /** "step N of M" for the shown step. */
  position: number;
  total: number;
  onSelect: (stepId: string) => void;
  onClose: () => void;
  returnFocus: () => HTMLElement | null;
}) {
  const id = useId();
  const box = useRef<HTMLDivElement>(null);
  const closeBtn = useRef<HTMLButtonElement>(null);
  const idx = steps.findIndex((s) => s.step_id === stepId);
  const step = steps[idx];
  const prev = idx > 0 ? steps[idx - 1] : undefined;
  const next = idx >= 0 && idx < steps.length - 1 ? steps[idx + 1] : undefined;
  const nav = useRef({ prev, next, onSelect, onClose });
  nav.current = { prev, next, onSelect, onClose };
  const back = useRef(returnFocus);

  useEffect(() => {
    const root = document.getElementById('root');
    // Lock the page behind the dialog: only the record content scrolls. Keep the scrollbar's width
    // so the page does not shift.
    const { body } = document;
    const prevOverflow = body.style.overflow;
    const prevPad = body.style.paddingRight;
    const bar = window.innerWidth - document.documentElement.clientWidth;
    body.style.overflow = 'hidden';
    if (bar > 0) body.style.paddingRight = `${bar}px`;
    root?.setAttribute('inert', '');
    root?.setAttribute('aria-hidden', 'true');
    closeBtn.current?.focus();
    const restore = back.current;
    function onKey(e: KeyboardEvent) {
      const n = nav.current;
      if (e.key === 'Escape') {
        e.preventDefault();
        n.onClose();
        return;
      }
      if (e.key === 'ArrowLeft' && n.prev) {
        e.preventDefault();
        n.onSelect(n.prev.step_id);
        return;
      }
      if (e.key === 'ArrowRight' && n.next) {
        e.preventDefault();
        n.onSelect(n.next.step_id);
        return;
      }
      if (e.key !== 'Tab' || !box.current) return;
      const items = [...box.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
      const first = items[0];
      const last = items[items.length - 1];
      if (!first || !last) return;
      if (
        e.shiftKey &&
        (document.activeElement === first || document.activeElement === box.current)
      ) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      body.style.overflow = prevOverflow;
      body.style.paddingRight = prevPad;
      root?.removeAttribute('inert');
      root?.removeAttribute('aria-hidden');
      restore()?.focus();
    };
  }, []);

  if (!step) return null;
  const skill = step.kind === 'gate' ? 'human gate' : step.skill_id;
  const kicker = `Step ${position} of ${total}${skill ? ` · ${skill}` : ''}${step.skill_version ? ` ${step.skill_version}` : ''}`;
  const footer: ReactNode = (
    <div className="record-foot">
      <div className="row gap-10">
        <button
          type="button"
          className="tm-btn btn-secondary"
          disabled={!prev}
          onClick={() => prev && onSelect(prev.step_id)}
        >
          Previous step
        </button>
        <button
          type="button"
          className="tm-btn btn-secondary"
          disabled={!next}
          onClick={() => next && onSelect(next.step_id)}
        >
          Next step
        </button>
      </div>
      <span className="small text-2">Arrow keys move between steps</span>
    </div>
  );
  return createPortal(
    <div className="dialog-backdrop record-backdrop">
      <div
        ref={box}
        className="record-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${id}-t`}
        aria-describedby={`${id}-k`}
        tabIndex={-1}
      >
        <div className="record-head">
          <div className="min-w-0">
            <p className="m-0 small text-2 strong" id={`${id}-k`}>
              {kicker}
            </p>
            <h2 className="record-title" id={`${id}-t`}>
              Check record · {step.step_id}
            </h2>
          </div>
          <button
            ref={closeBtn}
            type="button"
            className="record-close"
            aria-label="Close check record"
            onClick={onClose}
          >
            <svg
              width={18}
              height={18}
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              aria-hidden="true"
              focusable="false"
            >
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </div>
        <div className="record-scroll" tabIndex={0} role="region" aria-label="Check record details">
          <div aria-live="polite">
            <RecordBody step={step} />
          </div>
        </div>
        {footer}
      </div>
    </div>,
    document.body,
  );
}
