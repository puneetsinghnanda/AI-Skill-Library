import { Link } from 'react-router-dom';
import { useHome, useReleases, useRuns, useSkills } from '../api/queries';
import type { HomeData, WaitingItem } from '../api/types';
import { useView } from '../app/ViewContext';
import { CodeChip } from '../components/CodeChip';
import { IndeterminateBar, LiveDot } from '../components/Motion';
import { StatTile } from '../components/StatTile';
import { EmptyState, ErrorState, Section, Skeleton, SkeletonGrid } from '../components/States';
import { Badge, RunStatusPill, StatusBadge } from '../components/StatusBadge';
import { TableCard } from '../components/TableCard';
import { TableRegion } from '../components/TableRegion';
import { TitleBand } from '../components/TitleBand';
import { env } from '../config/env';
import { RUN_TEMPLATE } from '../content/commands';
import { askRoleLabel, signalLabel } from '../content/labels';
import { browserTimeZone, count, daysAgo, entityName, percent, relativeTime } from '../lib/format';
import { RunId } from '../components/RunId';
import { packStatus, type StatusWord } from '../lib/status';

type HomeSystem = HomeData['systems'][number];

function WaitingCard({ w }: { w: WaitingItem }) {
  if (w.kind === 'question') {
    return (
      <li className="row align-start gap-12 inset waiting-item">
        <StatusBadge status={{ tone: 'input', word: 'Question' }} />
        <div className="stack gap-4 min-w-0">
          <p className="m-0 body strong">
            <Link to={`/runs/${w.run_id}`}>
              {w.item} · {w.ticket_ref ?? <RunId id={w.run_id} short />}
            </Link>
          </p>
          <p className="m-0 xsmall text-2">
            {w.blocking ? 'Blocking · ' : ''}
            {askRoleLabel(w.ask_role)} decides
            {w.since ? ` · waiting since ${relativeTime(w.since) ?? ''}` : ''}
          </p>
          {w.file_url ? (
            <a className="xsmall" href={w.file_url} rel="noreferrer noopener">
              Open open-questions.md
            </a>
          ) : null}
        </div>
      </li>
    );
  }
  return (
    <li className="row align-start gap-12 inset waiting-item">
      <StatusBadge status={{ tone: 'esc', word: 'Approval' }} />
      <div className="stack gap-4 min-w-0">
        <p className="m-0 body strong">
          <Link to={`/runs/${w.run_id}`}>
            {w.item} · {w.ticket_ref ?? <RunId id={w.run_id} short />}
          </Link>
        </p>
        <p className="m-0 xsmall text-2">
          {w.reason_code ? `Reason: ${signalLabel(w.reason_code)}` : 'Gate approval'}
          {w.since ? ` · waiting since ${relativeTime(w.since) ?? ''}` : ''}
        </p>
      </div>
    </li>
  );
}

function CheckIcon() {
  return (
    <svg
      width={16}
      height={16}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d="M5 12l5 5L20 7" />
    </svg>
  );
}

/** "Fresh · 19 days ago", "Context pack missing", ... from the pack fields of /v1/me/home. */
function packWords(s: HomeSystem): StatusWord {
  const st = packStatus(s.pack_status);
  if (s.pack_status === 'fresh') {
    return {
      ...st,
      word: s.days_since_signed !== null ? `Fresh · ${daysAgo(s.days_since_signed)}` : 'Fresh',
    };
  }
  const extra = [
    s.days_since_signed !== null ? `${s.days_since_signed} days` : null,
    s.drift_files ? `${s.drift_files} files drift` : null,
  ]
    .filter(Boolean)
    .join(', ');
  return { ...st, word: `Context pack ${st.word.toLowerCase()}${extra ? ` · ${extra}` : ''}` };
}

/** Home: Engineer (redesign spec §7.1, design EngineerHomeTop; SDD-09 §4.4). */
export default function HomeEngineer() {
  const { me } = useView();
  const home = useHome(browserTimeZone());
  const runs = useRuns({ owner: 'me', limit: 5 });
  const role = home.data?.data.agent_role ?? me.agent_role ?? null;
  const skills = useSkills({ role: role ?? undefined, limit: 3 }, role !== null);
  const releases = useReleases(1);
  const myRuns = runs.data?.pages[0]?.data.items ?? [];
  // "My runs" side panel: the latest of the runs this page already loads, any status (no new
  // endpoint; spec §7.1). Live dot and bar only while that run is running.
  const running = myRuns.filter((r) => r.status === 'RUNNING');
  const latest = myRuns[0];
  const latestLive = latest?.status === 'RUNNING';
  const roleLabel = skills.data?.data.items[0]?.agent_role_label ?? null;
  const firstName = me.display_name?.trim().split(/\s+/)[0] || null;

  return (
    <>
      <TitleBand
        docTitle="Home"
        titleClassName="page-h1 greeting"
        title={firstName ? `Good to see you, ${firstName}` : 'Good to see you'}
        sub="Your runs, what needs you and the health of your systems."
        actions={
          <>
            <a className="tm-btn btn-secondary" href={env.marketplaceRepoUrl}>
              GitHub repo
            </a>
            <Link className="tm-btn btn-primary" to="/get-started">
              Install plugin
            </Link>
          </>
        }
      />

      <div className="page-body">
        <div className="tm-card start-run">
          <span className="start-run-label">Start a run</span>
          <div className="start-run-code">
            <CodeChip code={RUN_TEMPLATE} />
          </div>
          <span className="small text-2">Runs in Claude Code on your laptop</span>
        </div>

        <Section query={home} skeleton={<SkeletonGrid count={4} />}>
          {(h) => {
            const t = h.data.tiles;
            return (
              <div className="grid stat-grid">
                <StatTile label="Active runs" value={count(t.active_runs)} countUp />
                <StatTile
                  label="Waiting on you"
                  value={count(t.waiting_on_me.total)}
                  tone={t.waiting_on_me.total > 0 ? 'input' : undefined}
                  countUp
                  sub={`${t.waiting_on_me.questions} ${t.waiting_on_me.questions === 1 ? 'question' : 'questions'} · ${t.waiting_on_me.approvals} ${t.waiting_on_me.approvals === 1 ? 'approval' : 'approvals'}`}
                />
                <StatTile
                  label="First-try pass"
                  value={percent(t.my_first_try_pass.value)}
                  tone="pass"
                  countUp
                  sub={`Your last ${t.my_first_try_pass.n} steps`}
                />
                <StatTile label="PRs this month" value={count(t.my_prs_this_month)} countUp />
              </div>
            );
          }}
        </Section>

        <div className="split">
          <div className="main">
            <TableCard
              title="My recent runs"
              id="home-runs"
              aside={
                <Link className="tm-link" to="/insights">
                  All runs
                </Link>
              }
            >
              {runs.isPending ? (
                <Skeleton height={220} />
              ) : runs.isError ? (
                <div className="table-card-pad">
                  <ErrorState error={runs.error} onRetry={() => void runs.refetch()} />
                </div>
              ) : myRuns.length === 0 ? (
                <div className="table-card-pad">
                  <EmptyState title="No runs yet">
                    Start one in Claude Code with <span className="mono">{RUN_TEMPLATE}</span>.
                  </EmptyState>
                </div>
              ) : (
                <TableRegion label="My recent runs" minWidth={640}>
                  <thead>
                    <tr>
                      <th scope="col">Run</th>
                      <th scope="col">Ticket</th>
                      <th scope="col">Workflow · step</th>
                      <th scope="col">Status</th>
                      <th scope="col">Next</th>
                    </tr>
                  </thead>
                  <tbody>
                    {myRuns.map((r) => (
                      <tr key={r.run_id}>
                        <td>
                          <Link className="tm-link mono" to={`/runs/${r.run_id}`} title={r.run_id}>
                            <RunId id={r.run_id} short />
                          </Link>
                        </td>
                        <td className="nowrap">{r.ticket_ref ?? '—'}</td>
                        <td>
                          {r.workflow ?? '—'}
                          {r.current_step ? ` · ${r.current_step.step_id}` : ''}
                        </td>
                        <td>
                          <RunStatusPill label={r.status_label} />
                        </td>
                        <td>{r.next_action.text}</td>
                      </tr>
                    ))}
                  </tbody>
                </TableRegion>
              )}
            </TableCard>

            <section className="tm-card dashed stack gap-14" aria-labelledby="home-skills">
              <div className="row between gap-12">
                <div className="stack gap-4">
                  <h2 className="card-title" id="home-skills">
                    Skills for your role{roleLabel ? ` · ${roleLabel}` : ''}
                  </h2>
                  {role === null ? (
                    <p className="m-0 body text-2">
                      No role on your profile yet. Ask an admin to set one.
                    </p>
                  ) : null}
                </div>
                <Link
                  className="tm-btn btn-secondary"
                  to={role ? `/skills?role=${encodeURIComponent(role)}` : '/skills'}
                >
                  Browse all skills
                </Link>
              </div>
              {role === null ? null : (
                <Section
                  query={skills}
                  skeleton={<SkeletonGrid count={3} height={140} cls="g-220" />}
                >
                  {(s) =>
                    s.data.items.length === 0 ? (
                      <p className="m-0 body text-2">
                        No skills for your role yet. Browse all skills instead.
                      </p>
                    ) : (
                      <ul className="plain-list grid g-220">
                        {s.data.items.map((k) => (
                          <li key={k.id}>
                            <Link to={`/skills/${k.id}`} className="tm-card card-link skill-mini">
                              <span className="row gap-8">
                                <span className="strong mono">{k.id}</span>
                                <Badge>v{k.current_version}</Badge>
                              </span>
                              <span className="small text-2">{k.summary}</span>
                              <span className="self-start">
                                {k.first_try_pass === null ? (
                                  <Badge tone="retry">First-try: no data yet</Badge>
                                ) : (
                                  <StatusBadge
                                    status={{
                                      tone: k.first_try_pass < 0.8 ? 'input' : 'pass',
                                      word: `${percent(k.first_try_pass)} first-try`,
                                    }}
                                  />
                                )}
                              </span>
                            </Link>
                          </li>
                        ))}
                      </ul>
                    )
                  }
                </Section>
              )}
            </section>
          </div>

          <aside className="side" aria-label="Needs you, my runs, my systems and what is new">
            <section className="tm-card stack gap-12" aria-labelledby="home-needs">
              <h2 className="card-title" id="home-needs">
                Needs you
              </h2>
              <Section query={home} skeleton={<Skeleton height={120} />}>
                {(h) =>
                  h.data.waiting.length === 0 ? (
                    <p className="m-0 body row gap-12 nothing-waiting">
                      <span className="check-tile">
                        <CheckIcon />
                      </span>
                      Nothing is waiting on you.
                    </p>
                  ) : (
                    <ul className="plain-list stack gap-12">
                      {h.data.waiting.map((w) => (
                        <WaitingCard key={`${w.kind}-${w.run_id}-${w.item}`} w={w} />
                      ))}
                    </ul>
                  )
                }
              </Section>
              <p className="m-0 xsmall text-2">
                Question text stays in the companion repo; open the file to read and answer it.
              </p>
            </section>

            {latest ? (
              <section className="tm-card stack gap-12 running-now" aria-labelledby="home-running">
                <div className="row between gap-8">
                  <h2 className="card-title row gap-10" id="home-running">
                    {latestLive ? <LiveDot /> : null}
                    My runs
                  </h2>
                  {running.length ? <Badge tone="teal">{running.length} running</Badge> : null}
                </div>
                {latestLive ? <IndeterminateBar /> : null}
                <div className="row between gap-8">
                  <span className="small strong">Latest run</span>
                  <RunStatusPill label={latest.status_label} />
                </div>
                <p className="m-0 small text-2">
                  <Link className="mono" to={`/runs/${latest.run_id}`} title={latest.run_id}>
                    <RunId id={latest.run_id} short />
                  </Link>
                  {[latest.ticket_ref, latest.workflow]
                    .filter(Boolean)
                    .map((x) => ` · ${x}`)
                    .join('')}
                </p>
              </section>
            ) : null}

            <section className="tm-card stack gap-12" aria-labelledby="home-systems">
              <h2 className="card-title" id="home-systems">
                My systems
              </h2>
              <Section query={home} skeleton={<Skeleton height={80} />}>
                {(h) =>
                  h.data.systems.length === 0 ? (
                    <p className="body text-2 m-0">You have no systems yet.</p>
                  ) : (
                    <ul className="plain-list stack gap-10">
                      {h.data.systems.map((s) => (
                        <li key={s.system} className="row between gap-8">
                          <span>{entityName(s.system_name, s.system)}</span>
                          <StatusBadge status={packWords(s)} />
                        </li>
                      ))}
                    </ul>
                  )
                }
              </Section>
              <p className="m-0 small text-2">
                A stale pack caps confidence at Medium. Ask the tech lead to run{' '}
                <code className="mono">tsl context build</code>.
              </p>
            </section>

            <section className="tm-card stack gap-12" aria-labelledby="home-new">
              <h2 className="card-title" id="home-new">
                What&apos;s new
              </h2>
              <Section query={releases} skeleton={<Skeleton height={120} />}>
                {(r) => {
                  const rel = r.data.items[0];
                  if (!rel) return <p className="body text-2 m-0">No releases yet.</p>;
                  return (
                    <>
                      <p className="m-0 body">
                        <strong>Plugin {rel.plugin_version}</strong> released{' '}
                        <span className="text-2">· release {rel.tag}</span>
                      </p>
                      {rel.notes.map((n, i) => (
                        <div key={`${n.id ?? n.kind}-${i}`}>
                          <p className="m-0 body strong">
                            {n.id ? `${n.id}${n.version ? ` v${n.version}` : ''}` : n.kind}
                          </p>
                          <p className="m-0 xsmall text-2">{n.text}</p>
                        </div>
                      ))}
                    </>
                  );
                }}
              </Section>
            </section>
          </aside>
        </div>
      </div>
    </>
  );
}
