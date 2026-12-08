import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useSkill, useSkillQuality } from '../api/queries';
import type { SkillDetail as Skill } from '../api/types';
import { canOpenImprovement, useView } from '../app/ViewContext';
import { HBars } from '../components/Charts';
import { TableCard } from '../components/TableCard';
import { CodeChip } from '../components/CodeChip';
import { PageTitle } from '../components/Heading';
import laptop from '../assets/photos/laptop.jpg';
import { ArrowRightIcon, BlockIcon } from '../components/Icons';
import { MkHead, MkHero } from '../components/Marketing';
import { Reveal } from '../components/Motion';
import { StatTile } from '../components/StatTile';
import { EmptyState, ErrorState, Section, Skeleton, SkeletonGrid } from '../components/States';
import { Badge, StatusBadge } from '../components/StatusBadge';
import { Tabs, tabPanelProps } from '../components/Tabs';
import { TableRegion } from '../components/TableRegion';
import { env, pilotHref } from '../config/env';
import { runCommand } from '../content/commands';
import { count, humanize, localDate, percent } from '../lib/format';
import { BrandMark } from '../components/BrandMark';
import { BackLink } from '../components/TitleBand';
import { skillStatus } from '../lib/status';

const TABS = [
  { id: 'io', label: 'Inputs and outputs' },
  { id: 'quality', label: 'Quality' },
  { id: 'versions', label: 'Versions' },
  { id: 'workflows', label: 'Used in workflows' },
] as const;

function gateText(g: string | null): string {
  return g ? `, after the ${g} gate` : '';
}

function EngineerTabs({ skill }: { skill: Skill }) {
  const { me } = useView();
  const [params, setParams] = useSearchParams();
  const tab = TABS.some((t) => t.id === params.get('tab')) ? (params.get('tab') as string) : 'io';
  const quality = useSkillQuality(skill.id, { period: '90d' }, tab === 'quality');
  const select = (id: string) => {
    const next = new URLSearchParams(params);
    next.set('tab', id);
    setParams(next, { replace: true });
  };
  return (
    <section className="tm-wrap pt-32">
      <Tabs label="Skill details" items={TABS} selected={tab} onSelect={select} idPrefix="skill" />
      <div {...tabPanelProps('skill', tab)}>
        {tab === 'io' ? (
          <div className="split pt-20">
            <div className="main tm-card stack gap-12">
              <h2 className="h3 sm">Inputs</h2>
              {skill.current.inputs.length === 0 ? (
                <p className="body text-2 m-0">No declared inputs.</p>
              ) : (
                <ul className="plain-list io-list">
                  {skill.current.inputs.map((i) => (
                    <li key={i.name}>
                      <code className="mono">{i.schema ?? i.name}</code>
                      <Badge tone={i.required ? 'find' : 'retry'}>
                        {i.required ? 'Required' : 'Optional'}
                      </Badge>
                    </li>
                  ))}
                </ul>
              )}
              {skill.current.context_sections.length ? (
                <p className="m-0 small text-2">
                  Context pack: {skill.current.context_sections.join(', ')}
                </p>
              ) : null}
              <p className="m-0 small text-2">
                Size budget:{' '}
                {skill.current.size_budget_tokens
                  ? `${Math.round(skill.current.size_budget_tokens / 1000)}k tokens`
                  : 'not set'}{' '}
                · allowed tools: {skill.current.allowed_tools.join(', ') || 'none'}
              </p>
            </div>
            <div className="side tm-card stack gap-8">
              <h2 className="h3 sm">Output</h2>
              {skill.current.outputs.map((o) => (
                <p className="m-0 body" key={o.name}>
                  <code className="mono">{o.schema ?? o.name}</code>
                </p>
              ))}
              <p className="m-0 small text-2">
                Records: .checks.json · .review.json · .verification.json (signed)
              </p>
            </div>
          </div>
        ) : null}

        {tab === 'quality' ? (
          <div className="mt-20">
            <Section query={quality} skeleton={<Skeleton height={180} />}>
              {(qd) => (
                <div className="tm-card stack gap-14">
                  <h2 className="card-title">Top reasons a step did not pass first time</h2>
                  {qd.data.causes.length === 0 ? (
                    <p className="body text-2 m-0">
                      No failed first attempts in the last 90 days
                      {qd.data.first_attempts ? '' : ', or no runs yet'}.
                    </p>
                  ) : (
                    <HBars
                      label="Top reasons a step did not pass first time"
                      fill="fill-input"
                      items={qd.data.causes.map((c) => ({
                        label: `${c.label} (${c.code})`,
                        value: c.n,
                      }))}
                    />
                  )}
                  <p className="m-0 xsmall text-2">
                    From verification records (metadata only), {count(qd.data.first_attempts)} first
                    attempts, {qd.data.scope_level === 'org' ? 'all systems' : 'your systems'}.
                    {skill.owner_pseudonym ? ` Owner: ${skill.owner_pseudonym}.` : ''}
                  </p>
                  {canOpenImprovement(me, skill.id) ? (
                    <Link
                      className="tm-link self-start"
                      to={`/insights/skills/${skill.id}/improvement`}
                    >
                      Open improvement report →
                    </Link>
                  ) : null}
                </div>
              )}
            </Section>
          </div>
        ) : null}

        {tab === 'versions' ? (
          <TableCard title="Versions" id="skill-versions-title" className="mt-20">
            <TableRegion label="Versions">
              <thead>
                <tr>
                  <th scope="col">Version</th>
                  <th scope="col">Status</th>
                  <th scope="col">Eval pass</th>
                  <th scope="col">What changed</th>
                </tr>
              </thead>
              <tbody>
                {skill.versions.map((v) => (
                  <tr key={v.version}>
                    <td className="mono">{v.version}</td>
                    <td>
                      <StatusBadge status={skillStatus(v.status)} />
                    </td>
                    <td>{percent(v.eval_pass_rate) ?? 'No data yet'}</td>
                    <td>{v.changelog ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </TableRegion>
          </TableCard>
        ) : null}

        {tab === 'workflows' ? (
          skill.workflows.length === 0 ? (
            <div className="mt-20">
              <EmptyState title="Not used in a workflow yet">
                Run it on its own from Claude Code.
              </EmptyState>
            </div>
          ) : (
            <div className="grid g-280 pt-20" style={{ gap: 16 }}>
              {skill.workflows.map((w) => (
                <div className="tm-card" key={w.workflow_id}>
                  <h2 className="wf-card-id">{w.workflow_id}</h2>
                  <p className="small text-2" style={{ margin: '6px 0 0' }}>
                    Step {w.position} of {w.step_count}
                    {gateText(w.after_gate)}.
                  </p>
                </div>
              ))}
            </div>
          )
        ) : null}
      </div>
    </section>
  );
}

/** Skill detail (board SkillDetail; SDD-09 §4.7). Headline numbers are org-wide (class A). */
export default function SkillDetail() {
  const { skillId = '' } = useParams();
  const { view } = useView();
  const eng = view === 'engineer';
  const skill = useSkill(skillId);

  if (skill.isPending) {
    return (
      <div className="tm-wrap pt-32 stack gap-24">
        <PageTitle title="Skill">Skill</PageTitle>
        <Skeleton height={120} />
        <SkeletonGrid count={4} />
      </div>
    );
  }
  if (skill.isError) {
    return (
      <div className="tm-wrap pt-32 pb-56 stack gap-16">
        <BackLink to="/skills">All skills</BackLink>
        <PageTitle title="Skill">Skill not available</PageTitle>
        <ErrorState error={skill.error} />
      </div>
    );
  }
  const s = skill.data.data;
  const repoTree = `${env.marketplaceRepoUrl}/tree/${s.release_tag ?? 'main'}/plugins/truminds/skills/${s.id}`;
  const firstWf = s.workflows[0]?.workflow_id ?? null;
  const pilot = pilotHref(`Request a pilot: ${s.title}`);
  const why = s.portal.why_clients_care ?? [];
  const receives = s.portal.client_receives ?? [];

  if (!eng) {
    // Business view (design BizSkillDetail.html). Same skill query; the step position comes from
    // the skill's first workflow (no pod flow is fetched here).
    const wf = s.workflows[0] ?? null;
    const stats: { n: string | null; l: string; sub?: string }[] = [
      { n: count(s.quality.runs), l: 'runs in the last 90 days' },
      { n: percent(s.quality.first_try_pass), l: 'pass first time' },
      { n: percent(s.quality.band_mix.high), l: 'high confidence' },
      {
        n: percent(s.eval.pass_rate),
        l: 'signed eval pass rate',
        sub:
          s.eval.pass_rate !== null ? `v${s.eval.version} · ${s.eval.cases ?? 0} cases` : undefined,
      },
    ];
    const usedIn = s.pods.length ? (
      <>
        Included in{' '}
        {s.pods.map((p, i) => (
          <span key={p.id}>
            {i > 0 ? (i === s.pods.length - 1 ? ' and ' : ', ') : ''}
            the <strong className="strong">{p.title}</strong>
          </span>
        ))}
        , run by the {s.agent_role_label} agent.
      </>
    ) : (
      'Not part of a ready-made pod yet.'
    );
    return (
      <div className="marketing">
        <div className="print-only mk-print-photo">
          <img src={laptop} alt="" />
        </div>
        <div className="print-only tm-wrap mk-print-head" aria-hidden="true">
          <span className="row gap-8">
            <BrandMark size={28} />
            <span className="mk-sheet-word">truminds</span>
            <span className="small text-2">· AI Skill Library</span>
          </span>
          <p className="mk-sheet-kicker">Skill one-pager</p>
        </div>
        <MkHero
          docTitle={s.title}
          back={<BackLink to="/skills">All skills</BackLink>}
          pre={
            <>
              <span className="mk-chip-s">{s.agent_role_label}</span>
              <span className="mk-chip-s">{humanize(s.phase)} phase</span>
              <StatusBadge status={skillStatus(s.status)} />
            </>
          }
          title={s.title}
          lead={s.summary}
          actions={
            <span className="row gap-12 no-print">
              {s.pods[0] ? (
                <Link className="tm-btn btn-accent mk-btn-lg" to={`/pods/${s.pods[0].id}`}>
                  See the pod <ArrowRightIcon />
                </Link>
              ) : null}
              <button
                type="button"
                className="tm-btn btn-on-dark mk-btn-lg"
                onClick={() => window.print()}
              >
                Download one-pager
              </button>
              {pilot ? (
                <a className="tm-btn btn-on-dark mk-btn-lg" href={pilot}>
                  Request a pilot
                </a>
              ) : null}
            </span>
          }
          media={
            <ul className="plain-list mk-hero-stats" aria-label="Results">
              {stats.map((x) => (
                <li key={x.l}>
                  <span className="n">{x.n ?? 'No data yet'}</span>
                  <span className="l">
                    {x.l}
                    {x.sub ? ` · ${x.sub}` : ''}
                  </span>
                </li>
              ))}
            </ul>
          }
        />

        <div className="print-only tm-wrap mk-print-block">
          <h2 className="mk-print-h">Where it is used</h2>
          <p className="m-0">{usedIn}</p>
          <h2 className="mk-print-h">Results so far</h2>
          <dl className="mk-sheet-stats">
            {stats.slice(0, 3).map((x) => (
              <div key={x.l}>
                <dt>{x.l}</dt>
                <dd>{x.n ?? 'No data yet'}</dd>
              </div>
            ))}
          </dl>
        </div>
        <section className="mk-section no-print" aria-labelledby="skill-fit">
          <div className="tm-wrap">
            <MkHead
              id="skill-fit"
              kicker="Where it fits"
              title={
                wf
                  ? `Step ${wf.position} of ${wf.step_count}, from ticket to pull request`
                  : 'Where it fits'
              }
              sub={usedIn}
            />
            {wf ? (
              <ol
                className="mk-position mk-section-body"
                aria-label={`Step ${wf.position} of ${wf.step_count}`}
              >
                {Array.from({ length: wf.step_count }, (_, i) => (
                  <li
                    key={i}
                    className={i + 1 === wf.position ? 'on' : i + 1 < wf.position ? 'done' : ''}
                    aria-hidden="true"
                  >
                    {i + 1}
                  </li>
                ))}
              </ol>
            ) : null}
          </div>
        </section>

        <section className="mk-section mk-warm mk-print-plain" aria-label="Client value">
          <div className="tm-wrap mk-grid-auto">
            <Reveal className="mk-tile">
              <span className="mk-square mk-sq-2" aria-hidden="true">
                <BlockIcon kind="person" />
              </span>
              <h2 className="mk-tile-h sm">Why clients care</h2>
              {why.length ? (
                <ul className="list">
                  {why.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
              ) : (
                <p className="mk-tile-text">The skill owner has not written this yet.</p>
              )}
            </Reveal>
            <Reveal className="mk-tile" delay={1}>
              <span className="mk-square mk-sq-1" aria-hidden="true">
                <BlockIcon kind="skills" />
              </span>
              <h2 className="mk-tile-h sm">What the client receives</h2>
              {receives.length ? (
                <ul className="list">
                  {receives.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
              ) : (
                <p className="mk-tile-text">The skill owner has not written this yet.</p>
              )}
            </Reveal>
          </div>
        </section>
        <p className="print-only tm-wrap mk-sheet-foot">
          Aggregates only · no client names · {localDate(skill.data.meta.generated_at) ?? ''}
        </p>
      </div>
    );
  }

  return (
    <div className="pb-56">
      <section className="band-surface title-band on-dark">
        <div className="tm-wrap stack gap-14" style={{ paddingTop: 28, paddingBottom: 28 }}>
          <BackLink to="/skills" className="no-print">
            All skills
          </BackLink>
          <div className="row between align-start gap-20">
            <div style={{ flex: '1 1 560px', minWidth: 0 }}>
              <div className="row gap-8">
                <Badge>{s.agent_role_label}</Badge>
                <Badge>{humanize(s.phase)} phase</Badge>
                <StatusBadge status={skillStatus(s.status)} />
              </div>
              <PageTitle title={s.title} className="page-h1 mt-12">
                {s.title}
              </PageTitle>
              <p className="tm-sub" style={{ maxWidth: 760 }}>
                {s.summary}
              </p>
            </div>
            {eng ? (
              <div className="tm-card stack gap-10" style={{ flex: '0 1 380px' }}>
                <p className="m-0 small strong text-2">Use it in Claude Code</p>
                <CodeChip code={runCommand(firstWf)} />
                {s.workflows.length ? (
                  <p className="m-0 xsmall text-2">
                    Runs inside {s.workflows.map((w) => w.workflow_id).join(' and ')}
                    {s.workflows[0]?.after_gate
                      ? ` after the ${s.workflows[0].after_gate} gate`
                      : ''}
                    .
                  </p>
                ) : null}
                <div className="row gap-8">
                  <a className="tm-btn btn-ghost" href={repoTree}>
                    SKILL.md on GitHub
                  </a>
                  <Link className="tm-btn btn-primary" to="/get-started">
                    Install plugin
                  </Link>
                </div>
              </div>
            ) : (
              <div className="tm-card stack gap-10" style={{ flex: '0 1 380px' }}>
                <p className="m-0 small strong text-2">Offer it to a client</p>
                {s.pods.length ? (
                  <p className="m-0 body">
                    Included in{' '}
                    {s.pods.map((p, i) => (
                      <span key={p.id}>
                        {i > 0 ? (i === s.pods.length - 1 ? ' and ' : ', ') : ''}
                        the <strong>{p.title}</strong>
                      </span>
                    ))}
                    .
                  </p>
                ) : (
                  <p className="m-0 body">Not part of a ready-made pod yet.</p>
                )}
                <div className="row gap-8 no-print">
                  {s.pods[0] ? (
                    <Link className="tm-btn btn-primary" to={`/pods/${s.pods[0].id}`}>
                      See the pod
                    </Link>
                  ) : null}
                  <button type="button" className="tm-btn btn-ghost" onClick={() => window.print()}>
                    Download one-pager
                  </button>
                  {pilot ? (
                    <a className="tm-btn btn-ghost" href={pilot}>
                      Request a pilot
                    </a>
                  ) : null}
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      <div className="tm-wrap pt-24 grid g-200">
        <StatTile label="Runs, last 90 days" value={count(s.quality.runs)} />
        <StatTile label="First-try pass" value={percent(s.quality.first_try_pass)} tone="pass" />
        <StatTile label="High confidence" value={percent(s.quality.band_mix.high)} />
        <StatTile
          label="Signed eval pass rate"
          value={percent(s.eval.pass_rate)}
          sub={
            s.eval.pass_rate !== null
              ? `v${s.eval.version} · ${s.eval.cases ?? 0} cases`
              : undefined
          }
        />
      </div>

      {eng ? (
        <EngineerTabs skill={s} />
      ) : (
        <section className="tm-wrap pt-32 grid g-340">
          <div className="tm-card stack gap-10">
            <h2 className="h2-sm">Why clients care</h2>
            {why.length ? (
              <ul className="list">
                {why.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            ) : (
              <p className="body text-2 m-0">The skill owner has not written this yet.</p>
            )}
          </div>
          <div className="tm-card stack gap-10">
            <h2 className="h2-sm">What the client receives</h2>
            {receives.length ? (
              <ul className="list">
                {receives.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            ) : (
              <p className="body text-2 m-0">The skill owner has not written this yet.</p>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
