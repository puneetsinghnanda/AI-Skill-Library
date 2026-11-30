import { Fragment, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useRun } from '../api/queries';
import type { CheckRecord, RunDetail as Run, RunStep, SignalValue } from '../api/types';
import { useView } from '../app/ViewContext';
import { CodeChip } from '../components/CodeChip';
import { PageTitle } from '../components/Heading';
import { EmptyState, ErrorState, Skeleton } from '../components/States';
import { Badge, StatusBadge } from '../components/StatusBadge';
import { TableRegion } from '../components/TableRegion';
import { ToneIcon } from '../components/Icons';
import { askRoleLabel, SIGNAL_LABELS, signalLabel } from '../content/labels';
import { compactTokens, duration, localTime, minutes, relativeTime, usd } from '../lib/format';
import {
  runActivity,
  runProgress,
  stepStatus,
  type ActivityItem,
  type RunProgress,
  type StepView,
} from '../lib/runProgress';
import {
  bandStatus,
  ciStatus,
  outcomeStatus,
  packStatus,
  prStatus,
  runStatus,
} from '../lib/status';

function signalText(code: string, v: SignalValue | undefined): string {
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
function stepTotals(step: RunStep) {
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

function lastRecord(step: RunStep): CheckRecord | null {
  for (let i = step.attempts.length - 1; i >= 0; i--) {
    const r = step.attempts[i]?.record;
    if (r) return r;
  }
  return null;
}

function RecordPanel({ step }: { step: RunStep | undefined }) {
  if (!step) {
    return (
      <div className="tm-card stack gap-10">
        <h2 className="h3 sm">Check record</h2>
        <p className="body text-2 m-0">No step has a check record yet.</p>
      </div>
    );
  }
  const rec = lastRecord(step);
  const st = stepStatus(step);
  return (
    <div className="tm-card stack gap-10" aria-live="polite">
      <h2 className="h3 sm">Check record · {step.step_id}</h2>
      {rec ? (
        <>
          <p className="m-0 small text-2">
            Decided by {rec.decided_by ?? 'tsl'} · signed{' '}
            {rec.key_id ? <span className="mono">{rec.key_id}</span> : 'key unknown'} · {st.word}
          </p>
          <dl className="kv m-0">
            {Object.keys(SIGNAL_LABELS).map((code) => (
              <div key={code} style={{ display: 'contents' }}>
                <dt>{signalLabel(code)}</dt>
                <dd>{signalText(code, rec.signals?.[code])}</dd>
              </div>
            ))}
          </dl>
          <p className="m-0 xsmall text-2">
            {rec.gate_failures.length
              ? `Hard gates failed: ${rec.gate_failures.join(', ')}. `
              : 'Hard gates passed. '}
            {rec.caps.length ? `Caps: ${rec.caps.join(', ')}. ` : ''}
            Findings: {rec.findings.blocker ?? 0} blocker, {rec.findings.major ?? 0} major,{' '}
            {rec.findings.minor ?? 0} minor.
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
          <StepMetricsPanel step={step} />
        </>
      ) : (
        <p className="body text-2 m-0">This step has no check record yet.</p>
      )}
    </div>
  );
}

/** The selected step's run metrics over all its attempts (D1). */
function StepMetricsPanel({ step }: { step: RunStep }) {
  const m = stepTotals(step);
  if (!m) return null;
  const all = step.attempts.length;
  return (
    <>
      <h3 className="h3 sm m-0">
        Metrics · {m.measured === all ? '' : `${m.measured} of `}
        {all} {all === 1 ? 'attempt' : 'attempts'}
      </h3>
      <dl className="kv m-0">
        <dt>AI time</dt>
        <dd>{minutes(m.aiMs)}</dd>
        <dt>Engineer wait</dt>
        <dd>{minutes(m.waitMs)}</dd>
        {m.tokens ? (
          <>
            <dt>Model calls</dt>
            <dd>
              {m.tokens.calls} ({m.tokens.subagent} by subagents)
            </dd>
            <dt>Uncached input · out</dt>
            <dd>
              {compactTokens(m.tokens.input)} · {compactTokens(m.tokens.output)}
            </dd>
            <dt>Cache read</dt>
            <dd>{compactTokens(m.tokens.cacheRead)}</dd>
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
    </>
  );
}

const Spinner = () => <span className="run-spinner" aria-hidden="true" />;

/** "2 of 7 steps done · step 3 running · 4 waiting" */
function ProgressCard({
  d,
  p,
  motion,
  onMotion,
}: {
  d: Run;
  p: RunProgress;
  motion: boolean;
  onMotion: (v: boolean) => void;
}) {
  const total = p.steps.length;
  const live = d.run.status === 'RUNNING';
  const cur = p.current;
  const verb =
    cur?.state === 'active'
      ? 'running'
      : cur?.state === 'stopped'
        ? `stopped (${d.run.status_label.toLowerCase()})`
        : d.run.status_label.toLowerCase();
  const rest = [
    cur ? `step ${cur.n} ${verb}` : null,
    p.waiting ? `${p.waiting} waiting` : null,
    p.skipped ? `${p.skipped} with no record` : null,
  ].filter(Boolean);
  const doneText = `${p.done} of ${total} steps done`;
  return (
    <section className="tm-card" aria-labelledby="run-progress" style={{ padding: 24 }}>
      <div className="row between align-start gap-16">
        <div className="stack gap-4">
          <h2 id="run-progress" className="h2-sm">
            Run progress
          </h2>
          <p className="m-0 body text-2" aria-live="polite">
            <strong style={{ color: 'var(--tm-text)' }}>{doneText}</strong>
            {rest.length ? ` · ${rest.join(' · ')}` : ''}
          </p>
        </div>
        {live ? (
          <span className="row gap-16">
            <button
              type="button"
              className="tm-link run-motion-toggle no-print"
              onClick={() => onMotion(!motion)}
            >
              {motion ? 'Pause motion' : 'Play motion'}
            </button>
            <span className="row gap-8 small text-2">
              <Spinner />
              Live
            </span>
          </span>
        ) : null}
      </div>
      <div
        className="run-track mt-16"
        role="img"
        aria-label={`Progress: ${[doneText, ...rest].join(', ')}`}
      >
        {p.steps.map((s) => (
          <span key={s.step.step_id} className={`run-seg ${s.state}`} />
        ))}
      </div>
      <div className="run-steps-scroll" role="region" aria-label="Run steps" tabIndex={0}>
        <ol
          className="run-steps"
          aria-label="Steps of this run"
          style={{
            gridTemplateColumns: `repeat(${total}, minmax(0, 1fr))`,
            minWidth: total * 100,
          }}
        >
          {p.steps.map((s) => (
            <li
              key={s.step.step_id}
              className={`run-step ${s.state}`}
              aria-current={s === p.current ? 'step' : undefined}
            >
              <span className="run-node" aria-hidden="true">
                {s.state === 'done' ? (
                  <ToneIcon tone="pass" size={20} />
                ) : s.state === 'stopped' ? (
                  <ToneIcon tone="abort" size={20} />
                ) : (
                  s.n
                )}
              </span>
              <span className="stack gap-4">
                <span className="l">{s.step.step_id}</span>
                <span className="xsmall text-2">{s.short}</span>
              </span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

/** What the run is doing now and what a person has to do next. */
function NowCard({ d, p, engineer }: { d: Run; p: RunProgress; engineer: string }) {
  const { next_action: next, status } = d.run;
  const cur = p.current;
  const s = cur?.step;
  const live = status === 'RUNNING';
  const amber = status === 'PAUSED_INPUT' || status === 'PAUSED_APPROVAL';
  const gate = s?.kind === 'gate';
  const name = s ? (
    <span className="mono" style={{ fontSize: 20 }}>
      {s.step_id}
    </span>
  ) : null;
  const where = cur ? ` · step ${cur.n} of ${p.steps.length}` : '';
  const eyebrow = live ? 'Now running' : amber ? 'Paused' : 'Run ended';
  let title;
  if (live)
    title = gate ? (
      <>The run is at {name}</>
    ) : name ? (
      <>Claude is working on {name}</>
    ) : (
      'Claude is working'
    );
  else if (amber)
    title = name ? (
      <>
        {d.run.status_label} at {name}
      </>
    ) : (
      d.run.status_label
    );
  else if (name)
    title = (
      <>
        {d.run.status_label} at {name}
      </>
    );
  else title = d.run.status_label;
  const facts = [
    s && !gate && s.skill_id ? (
      <span key="skill">
        Skill <span className="mono">{s.skill_id}</span>
      </span>
    ) : null,
    gate ? <span key="gate">Human gate</span> : null,
    cur && !gate && cur.attempts ? <span key="att">attempt {cur.attempts}</span> : null,
    live ? (
      <span key="where">
        runs in Claude Code on {engineer}&apos;s laptop. This page only shows status.
      </span>
    ) : null,
  ].filter((x) => x !== null);
  const text = live && next.kind === 'none' ? 'None needed. Claude is working.' : next.text;
  return (
    <section
      className={`tm-card ${live ? 'run-now' : ''} ${amber ? 'amber' : ''}`.trim()}
      aria-labelledby="run-now"
      style={{ padding: 24 }}
    >
      <div className="row between align-start gap-16">
        <div className="row gap-14 align-start" style={{ flexWrap: 'nowrap', minWidth: 0 }}>
          <span className="tm-icon" aria-hidden="true">
            <TerminalIcon />
          </span>
          <div className="stack gap-4" style={{ minWidth: 0, overflowWrap: 'anywhere' }}>
            <p className="tm-eyebrow" style={amber ? { color: 'var(--tm-input-ink)' } : undefined}>
              {eyebrow}
              {where}
            </p>
            <h2 id="run-now" className="h2-md">
              {title}
            </h2>
            {facts.length ? (
              <p className={`m-0 body ${amber ? '' : 'text-2'}`.trim()}>
                {facts.map((f, i) => (
                  <Fragment key={i}>
                    {i ? ' · ' : null}
                    {f}
                  </Fragment>
                ))}
              </p>
            ) : null}
          </div>
        </div>
        {live ? (
          <span className="row gap-8 small strong" style={{ color: 'var(--tm-accent-ink)' }}>
            <span className="run-dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            Working
          </span>
        ) : null}
      </div>
      {live ? <div className="run-indet mt-20" aria-hidden="true" /> : null}
      <div className="row between gap-16 mt-20 inset">
        <div className="stack gap-4">
          <p className="m-0 strong" style={{ fontSize: 15 }}>
            Next action
          </p>
          <p className="m-0 body">{text}</p>
        </div>
        {next.command ? <CodeChip code={next.command} /> : null}
      </div>
    </section>
  );
}

function TerminalIcon() {
  return (
    <svg
      width={22}
      height={22}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d="M4 17l6-6-6-6" />
      <path d="M12 19h8" />
    </svg>
  );
}

function StepOutcome({ s }: { s: StepView }) {
  if (s.state === 'active')
    return (
      <span className="tm-badge b-teal">
        <Spinner />
        In progress
      </span>
    );
  if (s.status === null)
    return <span className="run-wait">{s.state === 'todo' ? 'Waiting' : 'No record'}</span>;
  if (s.state === 'paused' && !s.step.outcome)
    return <StatusBadge status={{ tone: 'input', word: s.short }} />;
  if (s.state === 'stopped' && !s.step.outcome)
    return <StatusBadge status={{ tone: 'cancel', word: 'Not finished' }} />;
  return <StatusBadge status={s.status} />;
}

const FEED_LIMIT = 8;
const FEED_FILL: Partial<Record<ActivityItem['tone'], string>> = {
  pass: 'fill-pass',
  find: 'fill-find',
  retry: 'fill-input',
  input: 'fill-input',
  esc: 'fill-esc',
  abort: 'fill-abort',
};

function ActivityCard({ items }: { items: ActivityItem[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? items : items.slice(0, FEED_LIMIT);
  return (
    <section className="tm-card stack gap-12" aria-labelledby="run-activity">
      <div className="row between">
        <h2 id="run-activity" className="h3 sm">
          Activity
        </h2>
        <span className="xsmall text-2">Newest first</span>
      </div>
      <ol className="run-feed">
        {shown.map((e) => (
          <li className="run-ev" key={e.key}>
            {e.tone === 'live' ? (
              <Spinner />
            ) : (
              <span
                className={`run-evdot ${FEED_FILL[e.tone] ?? 'fill-retry'}`}
                aria-hidden="true"
              />
            )}
            <div style={{ minWidth: 0 }}>
              <p className="m-0 body strong">{e.title}</p>
              <p className="m-0 xsmall text-2">
                {e.detail}
                {e.detail && e.at ? ' · ' : null}
                {e.at ? (
                  <time dateTime={e.at} title={localTime(e.at) ?? undefined}>
                    {relativeTime(e.at)}
                  </time>
                ) : null}
              </p>
            </div>
          </li>
        ))}
      </ol>
      {items.length > FEED_LIMIT ? (
        <button
          type="button"
          className="tm-link self-start"
          aria-expanded={all}
          onClick={() => setAll(!all)}
        >
          {all ? 'Show fewer' : `Show all ${items.length}`}
        </button>
      ) : null}
    </section>
  );
}

function RunBody({ d }: { d: Run }) {
  const r = d.run;
  const p = runProgress(d);
  const live = r.status === 'RUNNING';
  const [motion, setMotion] = useState(true);
  const withRecords = d.steps.filter((s) => lastRecord(s) !== null);
  // Until the viewer picks a step, the panel follows the newest record.
  const [picked, setPicked] = useState<string | null>(null);
  const selected = picked ?? withRecords[withRecords.length - 1]?.step_id ?? null;
  const measured = Boolean(d.step_metrics) || d.steps.some((x) => stepTotals(x) !== null);
  const prAt = p.steps.find((s) => s.step.kind === 'pr')?.n;
  const sel = d.steps.find((s) => s.step_id === selected);
  const engineer = r.engineer.display_name ?? r.engineer.pseudonym ?? 'unknown';
  const pack = packStatus(d.pack.status);

  return (
    <div className={motion ? 'run-motion' : undefined}>
      <section className="band-surface">
        <div className="tm-wrap stack gap-12" style={{ paddingTop: 28, paddingBottom: 24 }}>
          <Link className="tm-link self-start" to="/insights">
            ← Monitoring
          </Link>
          <div className="row between align-start gap-16">
            <div style={{ minWidth: 0 }}>
              <div className="row gap-12">
                <PageTitle title={`Run ${r.run_id}`} className="m-0 mono">
                  <span style={{ fontSize: 26, overflowWrap: 'anywhere' }}>{r.run_id}</span>
                </PageTitle>
                {live ? (
                  <span className="run-live">
                    <span className="run-pulse" aria-hidden="true">
                      <span />
                      <span />
                    </span>
                    {r.status_label}
                  </span>
                ) : (
                  <StatusBadge status={runStatus(r.status_label)} />
                )}
              </div>
              <p className="body text-2" style={{ margin: '8px 0 0' }}>
                {[
                  r.ticket_ref,
                  r.workflow
                    ? `${r.workflow}${r.workflow_version ? ` ${r.workflow_version}` : ''}`
                    : null,
                  r.system ? `system ${r.system}` : null,
                  `engineer ${engineer}`,
                  `context pack ${pack.word.toLowerCase()}${d.pack.signed_by ? ` (signed by ${d.pack.signed_by})` : ''}`,
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
              {r.is_partial ? (
                <p className="small" style={{ margin: '6px 0 0' }}>
                  <Badge tone="input">Some events have not arrived yet</Badge>
                </p>
              ) : null}
            </div>
            <div className="row gap-10">
              <CodeChip code={r.run_id} />
              <a
                className="tm-btn btn-ghost"
                href={d.links.companion_runs_url}
                rel="noreferrer noopener"
              >
                Companion repo
              </a>
            </div>
          </div>
        </div>
      </section>

      {p.steps.length ? (
        <div className="tm-wrap pt-24">
          <ProgressCard d={d} p={p} motion={motion} onMotion={setMotion} />
        </div>
      ) : null}

      <div className="tm-wrap pt-20 split">
        <div className="main" style={{ gap: 20 }}>
          <NowCard d={d} p={p} engineer={engineer} />

          <TableRegion label="Step details" minWidth={760}>
            <thead>
              <tr>
                <th scope="col">#</th>
                <th scope="col">Step</th>
                <th scope="col">Skill</th>
                <th scope="col">Outcome</th>
                <th scope="col">Confidence</th>
                <th scope="col">Attempts</th>
                {measured ? <th scope="col">AI time</th> : null}
                <th scope="col">Record</th>
              </tr>
            </thead>
            <tbody>
              {p.steps.map((v) => {
                const s = v.step;
                const band = bandStatus(s.band);
                const has = lastRecord(s) !== null;
                const m = stepTotals(s);
                return (
                  <tr
                    key={s.step_id}
                    className={
                      s.step_id === selected
                        ? 'selected'
                        : v.state === 'active'
                          ? 'run-row-active'
                          : undefined
                    }
                  >
                    <td>{v.n}</td>
                    <td className="strong">{s.step_id}</td>
                    <td className="mono" style={{ fontSize: 13 }}>
                      {s.kind === 'gate' ? 'human gate' : (s.skill_id ?? '—')}
                      {s.skill_version ? ` ${s.skill_version}` : ''}
                    </td>
                    <td>
                      <StepOutcome s={v} />
                    </td>
                    <td>{band ? <StatusBadge status={band} /> : '—'}</td>
                    <td>{v.attempts || '—'}</td>
                    {measured ? (
                      <td style={{ whiteSpace: 'nowrap' }}>
                        {m ? minutes(m.aiMs) : '—'}
                        {m && m.waitMs > 0 ? (
                          <span className="xsmall text-2" style={{ display: 'block' }}>
                            +{minutes(m.waitMs)} wait
                          </span>
                        ) : null}
                      </td>
                    ) : null}
                    <td>
                      {has ? (
                        <button
                          type="button"
                          className="tm-link"
                          aria-pressed={s.step_id === selected}
                          onClick={() => setPicked(s.step_id)}
                        >
                          View<span className="sr-only"> check record for {s.step_id}</span>
                        </button>
                      ) : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </TableRegion>

          {d.approvals.length ? (
            <TableRegion label="Approvals" minWidth={640}>
              <thead>
                <tr>
                  <th scope="col">Gate</th>
                  <th scope="col">Reason</th>
                  <th scope="col">Requested</th>
                  <th scope="col">Decision</th>
                  <th scope="col">Approver</th>
                  <th scope="col">Recorded</th>
                </tr>
              </thead>
              <tbody>
                {d.approvals.map((a) => (
                  <tr key={a.gate}>
                    <td className="mono">{a.gate}</td>
                    <td>{a.reason_code ? signalLabel(a.reason_code) : '—'}</td>
                    <td>{localTime(a.requested_at) ?? '—'}</td>
                    <td>
                      {a.decision ? <StatusBadge status={outcomeStatus(a.decision)} /> : 'Waiting'}
                    </td>
                    <td className={a.approver?.display_name ? '' : 'mono'}>
                      {a.approver ? (a.approver.display_name ?? a.approver.pseudonym) : '—'}
                    </td>
                    <td>{localTime(a.recorded_at) ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </TableRegion>
          ) : null}

          {/* With metrics: two short cards beside the long one. Without: side by side. */}
          <div className="grid g-320" style={{ gap: 16, alignItems: 'start' }}>
            <div className={d.step_metrics ? 'stack' : 'grid g-320'} style={{ gap: 16 }}>
              <div className="tm-card stack gap-10">
                <h2 className="h3 sm">Pull requests</h2>
                {d.pull_requests.length === 0 ? (
                  <p className="body text-2 m-0">
                    {r.status === 'COMPLETED'
                      ? 'No pull request for this run.'
                      : `No pull request yet. It opens ${prAt ? `after step ${prAt}` : 'at the end of the run'}.`}
                  </p>
                ) : (
                  <ul className="plain-list stack gap-8">
                    {d.pull_requests.map((p) => (
                      <li key={`${p.repo}-${p.number}`} className="row between gap-8">
                        <a href={p.url} rel="noreferrer noopener">
                          {p.repo} #{p.number}
                        </a>
                        <span className="row gap-6">
                          <StatusBadge status={prStatus(p.state, p.draft)} />
                          <StatusBadge status={ciStatus(p.ci_result)} />
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div className="tm-card stack gap-10">
                <h2 className="h3 sm">Tokens and cost</h2>
                {d.usage ? (
                  <dl className="kv m-0">
                    <dt>Tokens in</dt>
                    <dd>{compactTokens(d.usage.tokens_in)}</dd>
                    <dt>Tokens out</dt>
                    <dd>{compactTokens(d.usage.tokens_out)}</dd>
                    <dt>Cost</dt>
                    <dd>{usd(d.usage.cost_usd)}</dd>
                  </dl>
                ) : (
                  <p className="body text-2 m-0">No data yet.</p>
                )}
              </div>
            </div>
            {d.step_metrics ? (
              <div className="tm-card stack gap-10">
                <h2 className="h3 sm">Run metrics</h2>
                <dl className="kv m-0">
                  <dt>Attempts</dt>
                  <dd>
                    {d.step_metrics.attempts} ({d.step_metrics.retries}{' '}
                    {d.step_metrics.retries === 1 ? 'retry' : 'retries'})
                  </dd>
                  <dt>AI time</dt>
                  <dd>{minutes(d.step_metrics.ai_ms)}</dd>
                  <dt>Engineer wait</dt>
                  <dd>{minutes(d.step_metrics.wait_s * 1000)}</dd>
                  <dt>Model calls</dt>
                  <dd>
                    {d.step_metrics.calls === null
                      ? 'Unknown'
                      : `${d.step_metrics.calls} (${d.step_metrics.subagent_calls ?? 0} by subagents)`}
                  </dd>
                  {d.step_metrics.tokens ? (
                    <>
                      <dt>Uncached input</dt>
                      <dd>{compactTokens(d.step_metrics.tokens.input)}</dd>
                      <dt>Tokens out</dt>
                      <dd>{compactTokens(d.step_metrics.tokens.output)}</dd>
                      <dt>Cache read</dt>
                      <dd>{compactTokens(d.step_metrics.tokens.cache_read)}</dd>
                      <dt>Cache write</dt>
                      <dd>{compactTokens(d.step_metrics.tokens.cache_write)}</dd>
                    </>
                  ) : (
                    <>
                      <dt>Tokens</dt>
                      <dd>Unknown</dd>
                    </>
                  )}
                </dl>
                <p className="small text-2 m-0">
                  Steps only; the run loop between attempts is not counted.
                  {d.step_metrics.measured_attempts < d.step_metrics.attempts
                    ? ` Times measured on ${d.step_metrics.measured_attempts} of ${d.step_metrics.attempts} attempts.`
                    : ''}
                  {d.step_metrics.token_attempts < d.step_metrics.measured_attempts
                    ? ` Tokens counted on ${d.step_metrics.token_attempts} of ${d.step_metrics.measured_attempts} attempts (no Claude Code transcript on the others).`
                    : ''}
                </p>
              </div>
            ) : null}
          </div>
        </div>

        <aside
          className="side"
          aria-label="Activity, check record and open questions"
          style={{ gap: 16 }}
        >
          <ActivityCard items={runActivity(d, p)} />
          <RecordPanel step={sel} />
          {d.questions.length === 0 ? (
            <div className="tm-card">
              <h2 className="h3 sm">Open questions</h2>
              <p className="body text-2" style={{ margin: '8px 0 0' }}>
                No questions in this run.
              </p>
            </div>
          ) : (
            d.questions.map((q) => (
              <div className="tm-card stack gap-8" key={q.question_id}>
                <h2 className="h3 sm">{q.answered_at ? 'Answered question' : 'Open question'}</h2>
                <StatusBadge
                  className="self-start"
                  status={{ tone: q.answered_at ? 'pass' : 'input', word: q.question_id }}
                  suffix={`${q.blocking ? 'blocking' : 'non-blocking'} · ${askRoleLabel(q.ask_role).toLowerCase()}`}
                />
                <p className="m-0 small text-2">
                  {q.step_id ? `Asked at step ${q.step_id}` : 'Asked during the run'}
                  {q.age_s !== null
                    ? ` · ${q.answered_at ? 'answered after' : 'open for'} ${duration(q.age_s)}`
                    : ''}
                </p>
                {q.evidence_ref ? (
                  <p className="m-0 xsmall text-2">
                    Evidence: <span className="mono">{q.evidence_ref}</span>
                  </p>
                ) : null}
                <a className="tm-link self-start" href={q.file_url} rel="noreferrer noopener">
                  Read and answer in open-questions.md
                </a>
                <p className="m-0 xsmall text-2">The question text stays in the companion repo.</p>
              </div>
            ))
          )}
        </aside>
      </div>
    </div>
  );
}

/** Run detail (board RunDetail; SDD-09 §4.14). Engineer view only; Business is redirected. */
export default function RunDetail() {
  const { runId = '' } = useParams();
  const { me } = useView();
  const [names, setNames] = useState(false);
  const run = useRun(runId, names);
  if (run.isPending) {
    return (
      <div className="tm-wrap pt-32 stack gap-24">
        <PageTitle title="Run">Run</PageTitle>
        <Skeleton height={300} />
      </div>
    );
  }
  if (run.isError) {
    return (
      <div className="tm-wrap pt-32 pb-56 stack gap-16">
        <Link className="tm-link self-start" to="/insights">
          ← Monitoring
        </Link>
        <PageTitle title="Run">Run not available</PageTitle>
        <ErrorState error={run.error} />
      </div>
    );
  }
  return (
    <div className="pb-56">
      <RunBody d={run.data.data} key={runId} />
      {me.can_reveal_names ? (
        <div className="tm-wrap pt-20">
          <label className="toggle">
            <input type="checkbox" checked={names} onChange={(e) => setNames(e.target.checked)} />
            Show names
            <span className="xsmall text-2">(each reveal is recorded)</span>
          </label>
        </div>
      ) : null}
      {run.data.data.steps.length === 0 ? (
        <div className="tm-wrap pt-20">
          <EmptyState title="No steps yet">
            The run has started; its steps appear as events arrive.
          </EmptyState>
        </div>
      ) : null}
    </div>
  );
}
