import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { usePod, usePodFit, usePodRuns } from '../api/queries';
import type { PodDetail as Pod } from '../api/types';
import { useView } from '../app/ViewContext';
import { PageTitle } from '../components/Heading';
import { ArrowRightIcon } from '../components/Icons';
import { MkCtaBand, MkHead, MkHero, MkPhoto } from '../components/Marketing';
import { Reveal } from '../components/Motion';
import { ErrorState, Section, Skeleton } from '../components/States';
import { RunStatusPill, StatusBadge } from '../components/StatusBadge';
import { TableRegion } from '../components/TableRegion';
import { pilotHref } from '../config/env';
import { LEAD_LABEL, avatarClass, podAccentClass, podLook, roleInitials } from '../content/pods';
import { RunId } from '../components/RunId';
import { BackLink, TitleBand } from '../components/TitleBand';
import { fitStatus } from '../lib/status';
import { TeamAvatars } from './Pods';

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const num = (i: number) => String(i + 1).padStart(2, '0');

function FitCheck({ pod }: { pod: Pod }) {
  const { me } = useView();
  const systems = me.scope.projects.flatMap((p) => p.systems.map((s) => s.code));
  const [system, setSystem] = useState('');
  const fit = usePodFit(pod.id, system);
  return (
    <div className="tm-card stack gap-12">
      <h2 className="h3 sm">Fit check</h2>
      <label className="field">
        System
        <select value={system} onChange={(e) => setSystem(e.target.value)}>
          <option value="">Choose a system</option>
          {systems.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </label>
      {system === '' ? (
        <p className="body text-2 m-0">Pick one of your systems to check what this pod needs.</p>
      ) : (
        <Section query={fit} skeleton={<Skeleton height={80} />}>
          {(f) =>
            f.data.checks.length === 0 ? (
              <p className="body text-2 m-0">This pod declares no requirements.</p>
            ) : (
              <ul className="plain-list stack gap-8">
                {f.data.checks.map((c) => (
                  <li key={c.key} className="row between gap-8 inset">
                    <span className="body">
                      <span className="mono">{c.key}</span> · {c.detail}
                    </span>
                    <StatusBadge status={fitStatus(c.status)} />
                  </li>
                ))}
              </ul>
            )
          }
        </Section>
      )}
    </div>
  );
}

function ActiveRuns({ runs }: { runs: ReturnType<typeof usePodRuns> }) {
  return (
    <div className="tm-card stack gap-8">
      <h2 className="h3 sm">Active runs of this pod</h2>
      <Section query={runs} skeleton={<Skeleton height={120} />}>
        {(r) =>
          r.data.items.length === 0 ? (
            <p className="body text-2 m-0">None in your systems.</p>
          ) : (
            <TableRegion label="Active runs of this pod" minWidth={560}>
              <thead>
                <tr>
                  <th scope="col">Run</th>
                  <th scope="col">System</th>
                  <th scope="col">Ticket</th>
                  <th scope="col">Step</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {r.data.items.map((x) => (
                  <tr key={x.run_id}>
                    <td>
                      <Link
                        className="tm-link mono"
                        style={{ fontSize: 13 }}
                        to={`/runs/${x.run_id}`}
                        title={x.run_id}
                      >
                        <RunId id={x.run_id} short />
                      </Link>
                    </td>
                    <td className="mono">{x.system ?? '—'}</td>
                    <td>{x.ticket_ref ?? '—'}</td>
                    <td>
                      {x.current_step
                        ? `${x.current_step.step_id}${
                            x.current_step.position && x.current_step.step_count
                              ? ` (${x.current_step.position} of ${x.current_step.step_count})`
                              : ''
                          }`
                        : '—'}
                    </td>
                    <td>
                      <RunStatusPill label={x.status_label} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </TableRegion>
          )
        }
      </Section>
    </div>
  );
}

/** "Talk to us about this pod": the pilot contact if configured, else Get started (as on Home). */
function TalkButton({ pod, cls }: { pod: Pod; cls: string }) {
  const href = pilotHref(`About the ${pod.name}`) ?? '/get-started';
  const label = (
    <>
      Talk to us about this pod <ArrowRightIcon />
    </>
  );
  return href.startsWith('mailto:') ? (
    <a className={cls} href={href}>
      {label}
    </a>
  ) : (
    <Link className={cls} to={href}>
      {label}
    </Link>
  );
}

/** Pod detail (SDD-09 §4.10; designs BizPod*.html and EngPod*.html). */
export default function PodDetail() {
  const { podId = '' } = useParams();
  const { view } = useView();
  const eng = view === 'engineer';
  const pod = usePod(podId);
  const runs = usePodRuns(podId, { status: 'open' }, eng);

  if (pod.isPending) {
    return (
      <div className="tm-wrap pt-32 stack gap-24">
        <PageTitle title="Pod">Pod</PageTitle>
        <Skeleton height={200} />
      </div>
    );
  }
  if (pod.isError) {
    return (
      <div className="tm-wrap pt-32 pb-56 stack gap-16">
        <BackLink to="/pods">All pods</BackLink>
        <PageTitle title="Pod">Pod not available</PageTitle>
        <ErrorState error={pod.error} />
      </div>
    );
  }
  const p = pod.data.data;
  const roles = plural(p.team.length, 'role', 'roles');
  const accent = podAccentClass(p.id);

  if (!eng) {
    return (
      <div className={`marketing ${accent}`}>
        <MkHero
          docTitle={p.name}
          back={<BackLink to="/pods">All pods</BackLink>}
          title={p.name}
          lead={p.description ?? undefined}
          actions={
            <>
              <TalkButton pod={p} cls="tm-btn btn-accent mk-btn-lg" />
              <Link className="tm-btn btn-on-dark mk-btn-lg" to={`/pods/${p.id}/one-pager`}>
                Download one-pager
              </Link>
            </>
          }
          media={
            <MkPhoto
              src={podLook(p.id).photo}
              float={
                <>
                  <span className="mk-float-label">The team</span>
                  <TeamAvatars team={p.team} large />
                  <span className="small">
                    {roles} · {plural(p.skill_library.skills.length, 'skill area', 'skill areas')}
                  </span>
                </>
              }
            />
          }
        />

        {p.team.length ? (
          <section className="mk-section" aria-labelledby="pod-who">
            <div className="tm-wrap">
              <MkHead
                id="pod-who"
                kicker="Who is in the pod"
                title={`${roles}, one forward-deployed team`}
              />
              <ul className="plain-list pod-roles-grid mk-section-body">
                {p.team.map((role, i) => (
                  <Reveal as="li" className="pod-role-card mk-lift" key={role} delay={i}>
                    <span className={`${avatarClass(i)} pod-square`} aria-hidden="true">
                      {roleInitials(role)}
                    </span>
                    <span className="stack gap-4">
                      <span className="name">{role}</span>
                      {i === 0 ? <span className="pod-lead">{LEAD_LABEL}</span> : null}
                    </span>
                  </Reveal>
                ))}
              </ul>
            </div>
          </section>
        ) : null}

        {p.skill_library.summary || p.skill_library.skills.length ? (
          <section className="mk-section mk-dark on-dark" aria-labelledby="pod-skills">
            <div className="tm-wrap">
              <MkHead
                id="pod-skills"
                kicker="Truminds AI Skill Library"
                title="Reusable skills, built into how the team works"
                sub={p.skill_library.summary ?? undefined}
              />
              <ul className="plain-list pod-skill-chips mk-section-body" aria-label="Skill areas">
                {p.skill_library.skills.map((s) => (
                  <li key={s} className="pod-skill-chip">
                    {s}
                  </li>
                ))}
              </ul>
            </div>
          </section>
        ) : null}

        {p.business_problems.length ? (
          <section className="mk-section pod-problems-band" aria-labelledby="pod-problems">
            <div className="tm-wrap">
              <MkHead
                id="pod-problems"
                kicker="What business problems does it solve?"
                title="Built for these problems"
              />
              <ol className="plain-list pod-problems-grid mk-section-body">
                {p.business_problems.map((x, i) => (
                  <Reveal as="li" className="pod-problem-card mk-lift" key={x} delay={i}>
                    <span className="n" aria-hidden="true">
                      {num(i)}
                    </span>
                    <p>{x}</p>
                  </Reveal>
                ))}
              </ol>
            </div>
          </section>
        ) : null}

        <MkCtaBand
          id="pod-cta"
          title={`Bring the ${p.name} to your organisation`}
          sub="Tell us the problem. We will propose the team and a pilot with clear owners."
          actions={
            <>
              <TalkButton pod={p} cls="tm-btn btn-accent mk-btn-lg" />
              <Link className="tm-btn btn-on-dark mk-btn-lg" to="/pods">
                All pods
              </Link>
            </>
          }
        />
      </div>
    );
  }

  return (
    <div className={accent}>
      <TitleBand
        docTitle={p.name}
        back={<BackLink to="/pods">All pods</BackLink>}
        title={p.name}
        sub={p.description ?? undefined}
      />
      <div className="tm-wrap pt-24 pb-56 stack gap-24">
        {p.team.length ? (
          <section className="stack gap-14" aria-labelledby="pod-who">
            <div className="row between align-end gap-12">
              <h2 className="h2-md" id="pod-who">
                Who is in the pod
              </h2>
              <p className="small text-2 m-0">{roles}</p>
            </div>
            <ul className="plain-list pod-eng-roles">
              {p.team.map((role, i) => (
                <li className="tm-card" key={role}>
                  <div className="row gap-12" style={{ flexWrap: 'nowrap' }}>
                    <span className={`${avatarClass(i)} pod-square sm`} aria-hidden="true">
                      {roleInitials(role)}
                    </span>
                    <div style={{ minWidth: 0 }}>
                      <h3 className="m-0" style={{ fontSize: 15 }}>
                        {role}
                      </h3>
                      {i === 0 ? <p className="m-0 small text-2">{LEAD_LABEL}</p> : null}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        <div className="pod-eng-split">
          <div className="main">
            {p.skill_library.summary || p.skill_library.skills.length ? (
              <section className="tm-card stack gap-12" aria-labelledby="pod-skills">
                <h2 className="h3" id="pod-skills">
                  Truminds AI Skill Library
                </h2>
                {p.skill_library.summary ? (
                  <p className="body text-2 m-0">{p.skill_library.summary}</p>
                ) : null}
                <div className="row gap-6">
                  {p.skill_library.skills.map((s) => (
                    <span className="eng-chip mono" key={s}>
                      {s}
                    </span>
                  ))}
                </div>
                <Link className="tm-link strong" to="/skills">
                  Browse skills
                </Link>
              </section>
            ) : null}
            {p.business_problems.length ? (
              <section className="tm-card stack gap-8" aria-labelledby="pod-problems">
                <h2 className="h3" id="pod-problems">
                  What business problems does it solve?
                </h2>
                <ol className="pod-eng-problems">
                  {p.business_problems.map((x, i) => (
                    <li key={x}>
                      <span className="n" aria-hidden="true">
                        {num(i)}
                      </span>
                      {x}
                    </li>
                  ))}
                </ol>
              </section>
            ) : null}
          </div>
          <aside className="side" aria-label="Runs and fit check">
            <ActiveRuns runs={runs} />
            <FitCheck pod={p} />
          </aside>
        </div>
      </div>
    </div>
  );
}
