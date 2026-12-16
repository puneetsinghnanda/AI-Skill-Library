import { Fragment, useRef, useState, type ReactNode } from 'react';
import { useParams } from 'react-router-dom';
import { useRun } from '../api/queries';
import type { RunDetail as Run } from '../api/types';
import { useView } from '../app/ViewContext';
import { CodeChip, CopyButton } from '../components/CodeChip';
import { ToneIcon } from '../components/Icons';
import { IndeterminateBar, LiveDot } from '../components/Motion';
import { RunId } from '../components/RunId';
import { EmptyState, ErrorState, Skeleton } from '../components/States';
import { Badge, RunStatusPill, StatusBadge } from '../components/StatusBadge';
import { TableCard } from '../components/TableCard';
import { TableRegion } from '../components/TableRegion';
import { BackLink, TitleBand } from '../components/TitleBand';
import { askRoleLabel, signalLabel } from '../content/labels';
import {
  compactTokens,
  duration,
  entityName,
  localTime,
  minutes,
  relativeTime,
  usd,
} from '../lib/format';
import {
  runActivity,
  runProgress,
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
  reviewerStatus,
} from '../lib/status';
import { lastRecord, RecordDialog, stepTotals } from './run/record';

/**
 * Compact run progress (redesign spec §7.5): the done count, one segmented bar and a row of short
 * step labels. Same facts and accessible names as before: the bar is an image with the full text.
 */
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
    <section className="tm-card run-progress" aria-labelledby="run-progress">
      <div className="row between gap-12">
        <div className="row gap-12 min-w-0">
          <h2 id="run-progress" className="card-title">
            Run progress
          </h2>
          <p className="m-0 small text-2" aria-live="polite">
            <strong className="text-ink">{doneText}</strong>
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
              <LiveDot />
              Live
            </span>
          </span>
        ) : null}
      </div>
      <div
        className="sr-only"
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
          style={{ minWidth: p.steps.reduce((w, x) => w + 72 + x.step.step_id.length * 7.5, 0) }}
        >
          {p.steps.map((s) => (
            <li
              key={s.step.step_id}
              className={`run-step ${s.state}`}
              aria-current={s === p.current ? 'step' : undefined}
            >
              <span className="run-node" aria-hidden="true">
                {s.state === 'done' ? (
                  <ToneIcon tone="pass" size={14} />
                ) : s.state === 'stopped' ? (
                  <ToneIcon tone="abort" size={14} />
                ) : (
                  s.n
                )}
              </span>
              <span className="run-step-text">
                <span className="l">{s.step.step_id}</span>
                <span className="xsmall text-2">{s.short}</span>
              </span>
              <span className="run-link" aria-hidden="true" />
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
  if (status === 'COMPLETED') {
    const pr = d.pull_requests.find((x) => x.state === 'open') ?? d.pull_requests[0];
    const done = d.run.status_label === 'Completed';
    return (
      <section className="tm-card run-ended" aria-labelledby="run-now">
        <div className="row between align-center gap-16">
          <div className="stack gap-4 min-w-0">
            <p className={`kicker ${done ? 'kicker-green' : 'kicker-amber'}`}>
              {d.run.status_label}
            </p>
            <h2 id="run-now" className="h2-md">
              {done && pr && pr.state === 'open'
                ? `PR #${pr.number} is in review`
                : done && pr
                  ? `PR #${pr.number}`
                  : d.run.status_label}
            </h2>
          </div>
          {next.kind !== 'none' && next.text ? <Badge tone="find">Next: {next.text}</Badge> : null}
        </div>
        {next.command ? (
          <div className="mt-16">
            <CodeChip code={next.command} />
          </div>
        ) : null}
      </section>
    );
  }
  const cur = p.current;
  const s = cur?.step;
  const live = status === 'RUNNING';
  const amber = status === 'PAUSED_INPUT' || status === 'PAUSED_APPROVAL';
  const gate = s?.kind === 'gate';
  const name = s ? <span className="mono now-step">{s.step_id}</span> : null;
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
    >
      <div className="row between align-start gap-16">
        <div className="now-head">
          <div className="stack gap-4 min-w-0 break-any">
            <p className={`kicker ${amber ? 'kicker-amber' : ''}`.trim()}>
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
      </div>
      {live ? <IndeterminateBar className="mt-20" /> : null}
      <div className="row between gap-16 mt-20 now-next">
        <div className="stack gap-4">
          <p className="m-0 strong">Next action</p>
          <p className="m-0 body">{text}</p>
        </div>
        {next.command ? <CodeChip code={next.command} /> : null}
      </div>
    </section>
  );
}

function StepOutcome({ s }: { s: StepView }) {
  if (s.state === 'active')
    return (
      <span className="tm-badge b-teal">
        <LiveDot />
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

const FEED_SCROLL_AFTER = 3;
const FEED_FILL: Partial<Record<ActivityItem['tone'], string>> = {
  pass: 'fill-pass',
  find: 'fill-find',
  retry: 'fill-input',
  input: 'fill-input',
  esc: 'fill-esc',
  abort: 'fill-abort',
};

/**
 * Activity, newest first (spec §7.5). Every item is in the list; past three the list scrolls inside
 * the card (a focusable, labelled region) instead of the old "Show all N" toggle.
 */
function ActivityCard({ items }: { items: ActivityItem[] }) {
  const scrolls = items.length > FEED_SCROLL_AFTER;
  const list = (
    <ol className="run-feed">
      {items.map((e) => (
        <li className="run-ev" key={e.key}>
          {e.tone === 'live' ? (
            <LiveDot />
          ) : (
            <span className={`run-evdot ${FEED_FILL[e.tone] ?? 'fill-retry'}`} aria-hidden="true" />
          )}
          <div className="min-w-0">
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
  );
  return (
    <section className="tm-card stack gap-12" aria-labelledby="run-activity">
      <div className="row between">
        <h2 id="run-activity" className="card-title">
          Activity
        </h2>
        <span className="xsmall text-2">
          Newest first{scrolls ? ` · ${items.length} events` : ''}
        </span>
      </div>
      {scrolls ? (
        <div
          className="run-feed-scroll"
          role="region"
          aria-label="Activity, newest first"
          tabIndex={0}
        >
          {list}
        </div>
      ) : (
        list
      )}
      {scrolls ? (
        <p className="m-0 xsmall text-2" aria-hidden="true">
          Scroll for older events
        </p>
      ) : null}
    </section>
  );
}

/** "Name, tech lead": the name when revealed, else the pseudonym (SDD-09 §5.3). */
function packSigner(d: Run): string | null {
  const s = d.pack.signer;
  const who = s ? (s.display_name ?? s.pseudonym) : d.pack.signed_by;
  if (!who) return null;
  return s ? `${who}, ${askRoleLabel(s.role).toLowerCase()}` : who;
}

/** Reviewers and approvers of one PR. A reviewer with no portal user and no revealed name
 * shows as "Reviewer N". */
function PrReviewers({ pr }: { pr: Run['pull_requests'][number] }) {
  const list = pr.reviewers ?? [];
  if (!list.length) {
    return (
      <p className="m-0 xsmall text-2">
        {pr.reviewers_recorded === false ? 'Reviewers not recorded for this PR' : 'No reviews yet'}
      </p>
    );
  }
  return (
    <>
      <ul className="plain-list stack gap-4" aria-label={`Reviewers of ${pr.repo} #${pr.number}`}>
        {list.map((v, i) => {
          const name =
            v.person.display_name ?? v.person.pseudonym ?? `Reviewer ${v.reviewer_no ?? i + 1}`;
          return (
            <li
              key={v.person.pseudonym ?? `reviewer-${v.reviewer_no ?? i}`}
              className="row between gap-8 small"
            >
              <span className={v.person.display_name ? '' : 'mono'}>{name}</span>
              {v.waiting && v.state ? (
                // Asked to review again after their review: the PR waits on them.
                <StatusBadge
                  status={reviewerStatus(null)}
                  suffix={`was ${reviewerStatus(v.state).word.toLowerCase()}`}
                />
              ) : (
                <StatusBadge status={reviewerStatus(v.state)} />
              )}
            </li>
          );
        })}
      </ul>
      {pr.reviewers_recorded === false ? (
        // Reviewed before reviewers were stored: the list may miss earlier reviewers.
        <p className="m-0 xsmall text-2">Earlier reviews not recorded</p>
      ) : null}
    </>
  );
}

function RunBody({ d, showNames }: { d: Run; showNames: ReactNode }) {
  const r = d.run;
  const p = runProgress(d);
  const [motion, setMotion] = useState(true);
  const withRecords = d.steps.filter((s) => lastRecord(s) !== null);
  // The check record opens in a dialog from a step's View control (spec §7.5).
  const [open, setOpen] = useState<string | null>(null);
  const trigger = useRef<HTMLElement | null>(null);
  const measured = Boolean(d.step_metrics) || d.steps.some((x) => stepTotals(x) !== null);
  const prAt = p.steps.find((s) => s.step.kind === 'pr')?.n;
  const engineer = r.engineer.display_name ?? r.engineer.pseudonym ?? 'unknown';
  const pack = packStatus(d.pack.status);
  const signer = packSigner(d);
  const openN = p.steps.find((s) => s.step.step_id === open)?.n ?? 0;

  return (
    <div className={motion ? 'run-motion' : 'run-paused'}>
      <TitleBand
        docTitle={`Run ${r.run_id}`}
        titleClassName="page-h1 mono run-h1"
        title={<RunId id={r.run_id} />}
        back={<BackLink to="/insights">Monitoring</BackLink>}
        sub={[
          r.ticket_ref,
          r.workflow ? `${r.workflow}${r.workflow_version ? ` ${r.workflow_version}` : ''}` : null,
          r.system ? `system ${entityName(r.system_name, r.system)}` : null,
          `engineer ${engineer}`,
          `context pack ${pack.word.toLowerCase()}${signer ? ` (signed by ${signer})` : ''}`,
        ]
          .filter(Boolean)
          .join(' · ')}
        after={
          r.is_partial ? (
            <p className="m-0 small">
              <Badge tone="input">Some events have not arrived yet</Badge>
            </p>
          ) : null
        }
        actions={
          <>
            <CopyButton value={r.run_id} label="Copy run id" />
            <a
              className="tm-btn btn-light"
              href={d.links.companion_runs_url}
              rel="noreferrer noopener"
            >
              Companion repo
            </a>
          </>
        }
      >
        <RunStatusPill label={r.status_label} />
      </TitleBand>

      <div className="page-body">
        {p.steps.length ? <ProgressCard d={d} p={p} motion={motion} onMotion={setMotion} /> : null}

        <div className="split run-split">
          <div className="main">
            <NowCard d={d} p={p} engineer={engineer} />

            <TableCard title="Step details" id="run-steps-title">
              <TableRegion label="Step details" minWidth={640} className="run-steps-table">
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
                          s.step_id === open
                            ? 'selected'
                            : v.state === 'active'
                              ? 'run-row-active'
                              : undefined
                        }
                      >
                        <td>{v.n}</td>
                        <td className="strong">{s.step_id}</td>
                        <td className="mono small">
                          {s.kind === 'gate' ? 'human gate' : (s.skill_id ?? '—')}
                          {s.skill_id && s.skill_version ? ` ${s.skill_version}` : ''}
                        </td>
                        <td>
                          <StepOutcome s={v} />
                        </td>
                        <td>{band ? <StatusBadge status={band} /> : '—'}</td>
                        <td>{v.attempts || '—'}</td>
                        {measured ? (
                          <td className="nowrap">
                            {m ? minutes(m.aiMs) : '—'}
                            {m && m.waitMs > 0 ? (
                              <span className="xsmall text-2 block">+{minutes(m.waitMs)} wait</span>
                            ) : null}
                          </td>
                        ) : null}
                        <td>
                          {has ? (
                            <button
                              type="button"
                              className="tm-link"
                              aria-haspopup="dialog"
                              onClick={(e) => {
                                trigger.current = e.currentTarget;
                                setOpen(s.step_id);
                              }}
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
            </TableCard>

            {d.approvals.length ? (
              <TableCard title="Approvals" id="run-approvals-title">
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
                          {a.decision ? (
                            <StatusBadge status={outcomeStatus(a.decision)} />
                          ) : (
                            'Waiting'
                          )}
                        </td>
                        <td className={a.approver?.display_name ? '' : 'mono'}>
                          {a.approver ? (a.approver.display_name ?? a.approver.pseudonym) : '—'}
                        </td>
                        <td>{localTime(a.recorded_at) ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </TableRegion>
              </TableCard>
            ) : null}

            {d.step_metrics ? (
              <div className="tm-card stack gap-16">
                <div className="row between align-end gap-12">
                  <h2 className="card-title">Run metrics</h2>
                  <p className="small text-2 m-0">
                    Steps only; the run loop between attempts is not counted.
                  </p>
                </div>
                <dl className="run-figures m-0">
                  <div>
                    <dt>Attempts</dt>
                    <dd>
                      {d.step_metrics.attempts} ({d.step_metrics.retries}{' '}
                      {d.step_metrics.retries === 1 ? 'retry' : 'retries'})
                    </dd>
                  </div>
                  <div>
                    <dt>AI time</dt>
                    <dd>{minutes(d.step_metrics.ai_ms)}</dd>
                  </div>
                  <div>
                    <dt>Engineer wait</dt>
                    <dd>{minutes(d.step_metrics.wait_s * 1000)}</dd>
                  </div>
                  <div>
                    <dt>Model calls</dt>
                    <dd>
                      {d.step_metrics.calls === null
                        ? 'Unknown'
                        : `${d.step_metrics.calls} (${d.step_metrics.subagent_calls ?? 0} by subagents)`}
                    </dd>
                  </div>
                  {d.step_metrics.tokens ? (
                    <>
                      <div>
                        <dt>Uncached input</dt>
                        <dd>{compactTokens(d.step_metrics.tokens.input)}</dd>
                      </div>
                      <div>
                        <dt>Tokens out</dt>
                        <dd>{compactTokens(d.step_metrics.tokens.output)}</dd>
                      </div>
                      <div>
                        <dt>Cache read</dt>
                        <dd>{compactTokens(d.step_metrics.tokens.cache_read)}</dd>
                      </div>
                      <div>
                        <dt>Cache write</dt>
                        <dd>{compactTokens(d.step_metrics.tokens.cache_write)}</dd>
                      </div>
                    </>
                  ) : (
                    <div>
                      <dt>Tokens</dt>
                      <dd>Unknown</dd>
                    </div>
                  )}
                </dl>
                {d.step_metrics.measured_attempts < d.step_metrics.attempts ||
                d.step_metrics.token_attempts < d.step_metrics.measured_attempts ? (
                  <p className="small text-2 m-0">
                    {d.step_metrics.measured_attempts < d.step_metrics.attempts
                      ? ` Times measured on ${d.step_metrics.measured_attempts} of ${d.step_metrics.attempts} attempts.`
                      : ''}
                    {d.step_metrics.token_attempts < d.step_metrics.measured_attempts
                      ? ` Tokens counted on ${d.step_metrics.token_attempts} of ${d.step_metrics.measured_attempts} attempts (no Claude Code transcript on the others).`
                      : ''}
                  </p>
                ) : null}
              </div>
            ) : null}
            {showNames}
          </div>

          <aside className="side" aria-label="Pull requests, activity, open questions and tokens">
            <div className="tm-card stack gap-10">
              <h2 className="card-title">Pull requests</h2>
              {d.pull_requests.length === 0 ? (
                <p className="body text-2 m-0">
                  {r.status === 'COMPLETED'
                    ? 'No pull request for this run.'
                    : `No pull request yet. It opens ${prAt ? `after step ${prAt}` : 'at the end of the run'}.`}
                </p>
              ) : (
                <ul className="plain-list stack gap-8">
                  {d.pull_requests.map((pr) => (
                    <li key={`${pr.repo}-${pr.number}`} className="stack gap-6">
                      <div className="row between gap-8">
                        <a href={pr.url} rel="noreferrer noopener">
                          {pr.repo} #{pr.number}
                        </a>
                        <span className="row gap-6">
                          <StatusBadge status={prStatus(pr.state, pr.draft)} />
                          <StatusBadge status={ciStatus(pr.ci_result)} />
                        </span>
                      </div>
                      <PrReviewers pr={pr} />
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <ActivityCard items={runActivity(d, p)} />
            {d.questions.length === 0 ? (
              <div className="tm-card stack gap-8">
                <h2 className="card-title">Open questions</h2>
                <p className="body text-2 m-0">No questions in this run.</p>
              </div>
            ) : (
              d.questions.map((q) => (
                <div className="tm-card stack gap-8" key={q.question_id}>
                  <h2 className="card-title">
                    {q.answered_at ? 'Answered question' : 'Open question'}
                  </h2>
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
                  <p className="m-0 xsmall text-2">
                    The question text stays in the companion repo.
                  </p>
                </div>
              ))
            )}
            <div className="tm-card stack gap-10">
              <h2 className="card-title">Tokens and cost</h2>
              {d.usage ? (
                <dl className="kv-rows m-0">
                  <div>
                    <dt>Tokens in</dt>
                    <dd>{compactTokens(d.usage.tokens_in)}</dd>
                  </div>
                  <div>
                    <dt>Tokens out</dt>
                    <dd>{compactTokens(d.usage.tokens_out)}</dd>
                  </div>
                  <div>
                    <dt>Cost</dt>
                    <dd>{usd(d.usage.cost_usd)}</dd>
                  </div>
                </dl>
              ) : (
                <p className="body text-2 m-0">No data yet.</p>
              )}
            </div>
          </aside>
        </div>

        {d.steps.length === 0 ? (
          <EmptyState title="No steps yet">
            The run has started; its steps appear as events arrive.
          </EmptyState>
        ) : null}
      </div>

      {open ? (
        <RecordDialog
          steps={withRecords}
          stepId={open}
          position={openN}
          total={p.steps.length}
          onSelect={setOpen}
          onClose={() => setOpen(null)}
          returnFocus={() => trigger.current}
        />
      ) : null}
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
      <>
        <TitleBand
          docTitle="Run"
          title="Run"
          back={<BackLink to="/insights">Monitoring</BackLink>}
        />
        <div className="page-body">
          <Skeleton height={300} />
        </div>
      </>
    );
  }
  if (run.isError) {
    return (
      <>
        <TitleBand
          docTitle="Run"
          title="Run not available"
          back={<BackLink to="/insights">Monitoring</BackLink>}
        />
        <div className="page-body">
          <ErrorState error={run.error} />
        </div>
      </>
    );
  }
  const showNames = me.can_reveal_names ? (
    <label className="toggle">
      <input type="checkbox" checked={names} onChange={(e) => setNames(e.target.checked)} />
      Show names
      <span className="xsmall text-2">(each reveal is recorded)</span>
    </label>
  ) : null;
  return <RunBody d={run.data.data} key={runId} showNames={showNames} />;
}
