import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  useEngHealth,
  useEngRuns,
  useEngSkills,
  useEngUsage,
  useRuns,
  type EngParams,
} from '../api/queries';
import type { RunItem } from '../api/types';
import { canOpenImprovement, useView } from '../app/ViewContext';
import { BandBar, HBars, OutcomeBar } from '../components/Charts';
import { SearchIcon } from '../components/Icons';
import { StatTile } from '../components/StatTile';
import { EmptyState, ErrorState, Section, Skeleton, SkeletonGrid } from '../components/States';
import { RunStatusPill, StatusBadge } from '../components/StatusBadge';
import { TableCard } from '../components/TableCard';
import { TitleBand } from '../components/TitleBand';
import { Tabs, tabPanelProps } from '../components/Tabs';
import { TableRegion } from '../components/TableRegion';
import { policy } from '../config/policy';
import { ENG_TABS, codeWords, roleList, type EngTab } from '../content/labels';
import {
  compactTokens,
  count,
  daysAgo,
  decimal,
  duration,
  entityName,
  percent,
  relativeTime,
  usd,
} from '../lib/format';
import { RunId } from '../components/RunId';
import { matchesSkillSearch } from '../lib/skillSearch';
import { bandStatus, packStatus } from '../lib/status';

const PERIODS = [
  { id: '30d', label: 'Last 30 days' },
  { id: '90d', label: 'Last 90 days' },
] as const;

function engineerName(r: RunItem): string {
  return r.engineer.display_name ?? r.engineer.pseudonym ?? '—';
}

/* ------------------------------------------------------------------ Runs tab */
function RunsTab({ filters, names }: { filters: EngParams; names: boolean }) {
  const stats = useEngRuns(filters);
  const runs = useRuns({
    project: filters.project,
    system: filters.system,
    period: filters.period,
    include: names ? 'names' : undefined,
    limit: 25,
  });
  const items = runs.data?.pages.flatMap((p) => p.data.items) ?? [];
  return (
    <>
      <Section query={stats} skeleton={<SkeletonGrid count={5} />}>
        {(s) => {
          const c = s.data.status_counts;
          return (
            <>
              <div className="grid stat-grid-6">
                <StatTile
                  label="Running"
                  value={count(c.running)}
                  tone={c.running ? 'live' : undefined}
                  countUp
                />
                <StatTile
                  label="Paused for input"
                  value={count(c.paused_input)}
                  tone={c.paused_input ? 'input' : undefined}
                  countUp
                  sub={
                    s.data.oldest_input_wait_s !== null
                      ? `oldest waiting ${duration(s.data.oldest_input_wait_s)}`
                      : undefined
                  }
                />
                <StatTile
                  label="Waiting for approval"
                  value={count(c.paused_approval)}
                  tone={c.paused_approval ? 'esc' : undefined}
                  countUp
                />
                <StatTile label="Completed" value={count(c.completed)} tone="pass" countUp />
                <StatTile label="Cancelled" value={count(c.cancelled)} countUp />
                <StatTile
                  label="Aborted"
                  value={count(c.aborted)}
                  tone={c.aborted ? 'abort' : undefined}
                  countUp
                  sub={
                    s.data.aborted_by_code.length
                      ? s.data.aborted_by_code.map((a) => `${a.n} ${codeWords(a.code)}`).join(' · ')
                      : undefined
                  }
                />
              </div>
              <div className="tm-card stack gap-14 mt-24">
                <div className="row between gap-8">
                  <h2 className="card-title">Step outcomes</h2>
                  <span className="small text-2">
                    {count(s.data.step_outcomes.total)} harness decisions
                  </span>
                </div>
                {s.data.step_outcomes.total === 0 ? (
                  <p className="body text-2 m-0">No data yet.</p>
                ) : (
                  <OutcomeBar shares={s.data.step_outcomes} />
                )}
              </div>
            </>
          );
        }}
      </Section>

      <div className="mt-24">
        <TableCard
          title="Runs"
          id="mon-runs"
          aside={<span className="small text-2">Open a run for its steps and records</span>}
        >
          {runs.isPending ? (
            <Skeleton height={260} />
          ) : runs.isError ? (
            <div className="table-card-pad">
              <ErrorState error={runs.error} onRetry={() => void runs.refetch()} />
            </div>
          ) : items.length === 0 ? (
            <div className="table-card-pad">
              <EmptyState title="No runs in this view">
                Try a longer period, or another project or system.
              </EmptyState>
            </div>
          ) : (
            <>
              <TableRegion label="Runs" minWidth={980}>
                <thead>
                  <tr>
                    <th scope="col">Run</th>
                    <th scope="col">System</th>
                    <th scope="col">Ticket</th>
                    <th scope="col">Workflow</th>
                    <th scope="col">Step</th>
                    <th scope="col">Status</th>
                    <th scope="col">Band</th>
                    <th scope="col">Engineer</th>
                    <th scope="col">Updated</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((r) => {
                    const band = bandStatus(r.lowest_band);
                    return (
                      <tr key={r.run_id}>
                        <td>
                          <Link className="tm-link mono" to={`/runs/${r.run_id}`} title={r.run_id}>
                            <RunId id={r.run_id} short />
                          </Link>
                        </td>
                        <td>{entityName(r.system_name, r.system)}</td>
                        <td>{r.ticket_ref ?? '—'}</td>
                        <td>{r.workflow ?? '—'}</td>
                        <td>{r.current_step?.step_id ?? '—'}</td>
                        <td>
                          <RunStatusPill label={r.status_label} />
                        </td>
                        <td>{band ? <StatusBadge status={band} /> : '—'}</td>
                        <td className={r.engineer.display_name ? '' : 'mono'}>{engineerName(r)}</td>
                        <td>
                          <time
                            dateTime={r.updated_at ?? undefined}
                            title={r.updated_at ?? undefined}
                          >
                            {relativeTime(r.updated_at) ?? '—'}
                          </time>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </TableRegion>
            </>
          )}
        </TableCard>
        {runs.hasNextPage && !runs.isPending && !runs.isError && items.length > 0 ? (
          <button
            type="button"
            className="tm-btn btn-secondary mt-16"
            onClick={() => void runs.fetchNextPage()}
            disabled={runs.isFetchingNextPage}
          >
            {runs.isFetchingNextPage ? 'Loading more runs…' : 'Load more runs'}
          </button>
        ) : null}
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ Skill performance tab */
/** URL key of the Skill performance search; kept across tabs like the other filters. */
const SKILL_Q = 'skill_q';

function SkillsTab({ filters }: { filters: EngParams }) {
  const { me } = useView();
  const skills = useEngSkills(filters);
  const [params, setParams] = useSearchParams();
  const urlQ = params.get(SKILL_Q) ?? '';
  // The table filters on what is typed at once; the URL follows 250 ms later (replace, no history).
  const [text, setText] = useState(urlQ);
  // What this tab last wrote to the URL. Only a change from elsewhere (back/forward, a shared link)
  // is copied into the box; our own late write must not wipe what was typed after it.
  const written = useRef(urlQ);
  useEffect(() => {
    if (urlQ === written.current) return;
    written.current = urlQ;
    setText(urlQ);
  }, [urlQ]);
  useEffect(() => {
    const h = window.setTimeout(() => {
      if (text.trim() === urlQ) return;
      const next = new URLSearchParams(params);
      if (text.trim()) next.set(SKILL_Q, text.trim());
      else next.delete(SKILL_Q);
      written.current = text.trim();
      setParams(next, { replace: true });
    }, 250);
    return () => window.clearTimeout(h);
  }, [text, urlQ, params, setParams]);
  const searching = text.trim() !== '';
  const searchBox = useRef<HTMLInputElement>(null);
  function clearSearch() {
    setText('');
    searchBox.current?.focus(); // the Clear button goes away; focus stays on the search
  }

  return (
    <Section query={skills} skeleton={<Skeleton height={320} />}>
      {(s) => {
        const shown = s.data.items.filter((k) => matchesSkillSearch(k, text));
        return s.data.items.length === 0 ? (
          <EmptyState title="No skill steps in this view">
            Try a longer period, or another project or system.
          </EmptyState>
        ) : (
          <TableCard
            title="Skill performance"
            id="eng-skills-title"
            aside={
              <p className="band-key m-0" aria-hidden="true">
                <span>
                  <span className="dot fill-pass" />
                  High
                </span>
                <span>
                  <span className="dot fill-find" />
                  Medium
                </span>
                <span>
                  <span className="dot fill-esc" />
                  Low
                </span>
              </p>
            }
            footer={
              <p className="xsmall text-2 m-0">
                Bar: green High, blue Medium, orange Low. Skills under{' '}
                {percent(policy.firstTryTarget)} first-try go to the owner&apos;s improvement
                report.
              </p>
            }
          >
            <div className="table-card-search stack gap-8">
              <form
                role="search"
                aria-label="Search skill performance"
                onSubmit={(e) => e.preventDefault()}
              >
                <label className="search-large on-card">
                  <SearchIcon size={18} />
                  <span className="sr-only">Search by skill or version</span>
                  <input
                    ref={searchBox}
                    type="search"
                    value={text}
                    maxLength={60}
                    onChange={(e) => setText(e.target.value)}
                    placeholder='Search by skill or version, e.g. "design" or "1.4"'
                  />
                </label>
              </form>
              <p className="xsmall text-2 m-0" role="status">
                {searching
                  ? `Showing ${count(shown.length)} of ${count(s.data.items.length)} skill versions`
                  : ''}
              </p>
            </div>
            <TableRegion label="Skill performance" minWidth={1080}>
              <thead>
                <tr>
                  <th scope="col">Skill</th>
                  <th scope="col">Version</th>
                  <th scope="col">Runs</th>
                  <th scope="col">First-try pass</th>
                  <th scope="col">Bands High / Medium / Low</th>
                  <th scope="col">Retries per step</th>
                  <th scope="col">Human overrides</th>
                  <th scope="col">Top failure cause</th>
                  <th scope="col">Open flags</th>
                </tr>
              </thead>
              <tbody>
                {shown.length === 0 ? (
                  <tr>
                    <td colSpan={9}>
                      <span className="body">No skill or version matches “{text.trim()}”.</span>{' '}
                      <button type="button" className="tm-link" onClick={clearSearch}>
                        Clear search
                      </button>
                    </td>
                  </tr>
                ) : null}
                {shown.map((k) => (
                  <tr key={`${k.skill_id}-${k.version}`}>
                    <td className="strong">
                      <Link className="tm-link" to={`/skills/${k.skill_id}`}>
                        {k.skill_id}
                      </Link>
                    </td>
                    <td className="mono" style={{ fontSize: 13 }}>
                      {k.version}
                    </td>
                    <td>{count(k.runs)}</td>
                    <td>
                      {k.first_try_pass === null ? (
                        'No data yet'
                      ) : (
                        <StatusBadge
                          status={{
                            tone: k.below_target ? 'input' : 'pass',
                            word: percent(k.first_try_pass) ?? '',
                          }}
                          suffix={k.below_target ? 'below target' : undefined}
                        />
                      )}
                    </td>
                    <td>
                      <BandBar mix={k.band_mix} />
                    </td>
                    <td>{decimal(k.retries_per_step) ?? '—'}</td>
                    <td>{percent(k.override_rate) ?? '—'}</td>
                    <td style={{ fontSize: 13 }}>
                      {k.top_cause ? `${k.top_cause.label} (${k.top_cause.code})` : '—'}
                    </td>
                    <td>
                      {k.open_flags > 0 && canOpenImprovement(me, k.skill_id) ? (
                        <Link className="tm-link" to={`/insights/skills/${k.skill_id}/improvement`}>
                          {k.open_flags} open
                          <span className="sr-only">
                            {' '}
                            flags: improvement report for {k.skill_id}
                          </span>
                        </Link>
                      ) : (
                        k.open_flags
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </TableRegion>
          </TableCard>
        );
      }}
    </Section>
  );
}

/* ------------------------------------------------------------------ Usage tab */
function UsageTab({ filters }: { filters: EngParams }) {
  const usage = useEngUsage(filters);
  return (
    <Section query={usage} skeleton={<SkeletonGrid count={5} />}>
      {(u) => {
        const d = u.data;
        return (
          <>
            <div className="grid g-200">
              <StatTile label="Active engineers" value={count(d.active_engineers)} />
              <StatTile label="Runs started" value={count(d.runs_started)} />
              <StatTile label="PR merge rate" value={percent(d.pr_merge_rate)} />
              <StatTile
                label="PRs without a run record"
                value={count(d.prs_without_run)}
                tone={d.prs_without_run ? 'input' : undefined}
                sub="code changed outside the plugin"
              />
              <StatTile
                label="PRs with changes requested"
                value={percent(d.changes_requested_share)}
                sub="share of opened PRs"
              />
            </div>
            <div className="split usage-split mt-16">
              <div className="main stack gap-16">
                <div className="tm-card stack gap-12">
                  <h2 className="card-title">Runs by workflow</h2>
                  {d.runs_by_workflow.length === 0 ? (
                    <p className="body text-2 m-0">No data yet.</p>
                  ) : (
                    <HBars
                      label="Runs by workflow"
                      mono
                      items={d.runs_by_workflow.map((w) => ({
                        label: w.workflow_id,
                        value: w.runs,
                      }))}
                    />
                  )}
                  <p className="m-0 xsmall text-2">
                    Engineers are shown by pseudonym (eng-xxxx). Names are visible only to{' '}
                    {roleList(policy.rd1NameRevealRoles)}, and only when they ask for them.
                  </p>
                </div>
                <TableCard title="Weekly active engineers and runs" id="eng-weekly-title">
                  {d.weekly.length === 0 ? (
                    <p className="body text-2 m-0 table-card-pad">No data yet.</p>
                  ) : (
                    <TableRegion label="Weekly active engineers and runs started">
                      <thead>
                        <tr>
                          <th scope="col">Week</th>
                          <th scope="col">Active engineers</th>
                          <th scope="col">Runs started</th>
                        </tr>
                      </thead>
                      <tbody>
                        {d.weekly.map((w) => (
                          <tr key={w.week}>
                            <td className="mono">{w.week}</td>
                            <td>{w.active_engineers}</td>
                            <td>{w.runs_started}</td>
                          </tr>
                        ))}
                      </tbody>
                    </TableRegion>
                  )}
                </TableCard>
              </div>
              <div className="side">
                <TableCard title="Average tokens and cost per run" id="eng-cost-title">
                  {d.cost_by_workflow.length === 0 ? (
                    <p className="body text-2 m-0 table-card-pad">No data yet.</p>
                  ) : (
                    <TableRegion
                      label="Average tokens and cost per run, by workflow"
                      minWidth={260}
                    >
                      <thead>
                        <tr>
                          <th scope="col">Workflow</th>
                          <th scope="col">Avg tokens</th>
                          <th scope="col">Avg cost</th>
                        </tr>
                      </thead>
                      <tbody>
                        {d.cost_by_workflow.map((w) => (
                          <tr key={w.workflow_id}>
                            <td className="mono">{w.workflow_id}</td>
                            <td>{compactTokens(w.avg_tokens)}</td>
                            <td>{usd(w.avg_cost_usd)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </TableRegion>
                  )}
                </TableCard>
              </div>
            </div>
          </>
        );
      }}
    </Section>
  );
}

/* ------------------------------------------------------------------ Health tab */
function HealthTab({ filters }: { filters: EngParams }) {
  const health = useEngHealth(filters);
  return (
    <Section query={health} skeleton={<SkeletonGrid count={3} height={200} cls="g-320" />}>
      {(h) => {
        const d = h.data;
        return (
          <div className="stack gap-24">
            <div className="tm-card stack gap-10">
              <div className="row between align-center gap-12">
                <h2 className="card-title">Context packs</h2>
                <p className="m-0 small text-2">
                  {d.fresh_systems} of {d.packs.length} systems have a fresh pack
                </p>
              </div>
              {d.packs.length === 0 ? (
                <p className="body text-2 m-0">No systems in this view.</p>
              ) : (
                <ul className="plain-list stack gap-10">
                  {d.packs.map((p) => {
                    const st = packStatus(p.status);
                    const extra =
                      p.status === 'fresh'
                        ? p.days_since_signed !== null
                          ? `signed ${daysAgo(p.days_since_signed)}`
                          : undefined
                        : [
                            p.days_since_signed !== null ? `${p.days_since_signed} days` : null,
                            p.drift_files ? `${p.drift_files} files drift` : null,
                          ]
                            .filter(Boolean)
                            .join(', ') || undefined;
                    return (
                      <li key={p.system} className="row between gap-8">
                        <span>{entityName(p.system_name, p.system)}</span>
                        <StatusBadge status={st} suffix={extra} />
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
            <section className="stack gap-12" aria-labelledby="eng-ci-title">
              <h2 className="card-title" id="eng-ci-title">
                CI verification
              </h2>
              <div className="grid g-200">
                <StatTile label="PRs verified" value={count(d.ci.verified)} />
                <StatTile
                  label="Missing records"
                  value={count(d.ci.e_ci_01)}
                  tone={d.ci.e_ci_01 ? 'input' : undefined}
                  sub="E-CI-01"
                />
                <StatTile
                  label="Signature problems"
                  value={count(d.ci.e_ci_02)}
                  tone={d.ci.e_ci_02 ? 'abort' : undefined}
                  sub="E-CI-02"
                />
                <StatTile
                  label="Re-check mismatch"
                  value={count(d.ci.e_ci_03)}
                  tone={d.ci.e_ci_03 ? 'abort' : undefined}
                  sub="E-CI-03"
                />
              </div>
            </section>
            <section className="stack gap-12" aria-labelledby="eng-tel-title">
              <h2 className="card-title" id="eng-tel-title">
                Telemetry and plugin
              </h2>
              {d.telemetry === null ? (
                <p className="body text-2 m-0">
                  Shown to tech leads, engineering leads and admins.
                </p>
              ) : (
                <div className="grid g-200">
                  <StatTile label="Events received today" value={count(d.telemetry.events_today)} />
                  <StatTile
                    label="Devices with queued events"
                    value={count(d.telemetry.devices_with_queue)}
                    tone={d.telemetry.devices_with_queue ? 'input' : undefined}
                  />
                  <StatTile
                    label={`Engineers on plugin ${d.telemetry.plugin_spread.latest ?? 'latest'}`}
                    value={`${d.telemetry.plugin_spread.on_latest} of ${d.telemetry.plugin_spread.active}`}
                  />
                  <StatTile
                    label="Policy blocks by hooks"
                    value={count(d.telemetry.policy_blocks)}
                  />
                </div>
              )}
            </section>
          </div>
        );
      }}
    </Section>
  );
}

/** Insights: Engineering monitoring (board InsightsEngineer; SDD-09 §4.13). Filters live in the URL. */
export default function InsightsEngineering() {
  const { me } = useView();
  const { tab: rawTab } = useParams();
  const tab: EngTab = (ENG_TABS.find((t) => t.id === rawTab)?.id ?? 'runs') as EngTab;
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [names, setNames] = useState(false);

  const projects = me.scope.projects;
  const project = params.get('project') ?? '';
  const systemsInView = (project ? projects.filter((p) => p.code === project) : projects).flatMap(
    (p) => p.systems,
  );
  const rawSystem = params.get('system') ?? '';
  const system = systemsInView.some((s) => s.code === rawSystem) ? rawSystem : '';
  const period = params.get('period') === '90d' ? '90d' : '30d';
  const filters: EngParams = {
    project: project || undefined,
    system: system || undefined,
    period,
  };

  function setFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key === 'project') next.delete('system');
    setParams(next, { replace: true });
  }

  function selectTab(id: string) {
    const qs = params.toString();
    navigate(`/insights/engineering/${id}${qs ? `?${qs}` : ''}`);
  }

  return (
    <>
      <TitleBand
        docTitle="Monitoring"
        title="Monitoring"
        sub="Runs, quality and health. Metadata only."
      />
      <div className="page-body monitoring">
        <div className="filter-row">
          <div className="filter-selects">
            <label className="field">
              Project
              <select value={project} onChange={(e) => setFilter('project', e.target.value)}>
                <option value="">All my projects</option>
                {projects.map((p) => (
                  <option key={p.code} value={p.code}>
                    {entityName(p.name, p.code)}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              System
              <select value={system} onChange={(e) => setFilter('system', e.target.value)}>
                <option value="">All systems</option>
                {systemsInView.map((s) => (
                  <option key={s.code} value={s.code}>
                    {entityName(s.name, s.code)}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Period
              <select
                value={period}
                onChange={(e) =>
                  setFilter('period', e.target.value === '30d' ? '' : e.target.value)
                }
              >
                {PERIODS.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {me.can_reveal_names && tab === 'runs' ? (
            <label className="toggle">
              <input type="checkbox" checked={names} onChange={(e) => setNames(e.target.checked)} />
              Show names
              <span className="text-2">(each reveal is recorded)</span>
            </label>
          ) : null}
        </div>
        <Tabs
          label="Monitoring views"
          items={ENG_TABS}
          selected={tab}
          onSelect={selectTab}
          idPrefix="mon"
          flat
        />
        <section className="monitoring-panel" {...tabPanelProps('mon', tab)}>
          {projects.length === 0 ? (
            <EmptyState title="No systems in your scope yet">
              Ask your tech lead to grant you access to a system.
            </EmptyState>
          ) : tab === 'runs' ? (
            <RunsTab filters={filters} names={names} />
          ) : tab === 'skills' ? (
            <SkillsTab filters={filters} />
          ) : tab === 'usage' ? (
            <UsageTab filters={filters} />
          ) : (
            <HealthTab filters={filters} />
          )}
          <p className="small text-2 mt-24">Refreshes every 5 minutes. Times in your local time.</p>
        </section>
      </div>
    </>
  );
}
