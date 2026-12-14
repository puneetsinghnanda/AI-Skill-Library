import { Link } from 'react-router-dom';
import { usePods } from '../api/queries';
import type { PodCard } from '../api/types';
import { useView } from '../app/ViewContext';
import team from '../assets/photos/team.jpg';
import { BrandMark } from '../components/BrandMark';
import { ArrowRightIcon } from '../components/Icons';
import { MkCtaBand, MkHead, MkHero, MkPhoto, countWord } from '../components/Marketing';
import { Reveal } from '../components/Motion';
import { TitleBand } from '../components/TitleBand';
import { EmptyState, Section, SkeletonGrid } from '../components/States';
import { Badge } from '../components/StatusBadge';
import { pilotHref } from '../config/env';
import { avatarClass, podAccentClass, podLook, roleInitials } from '../content/pods';

const BUILD_COPY = 'Assemble roles and skills into a custom pod. Coming in Phase 3.';

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** Overlapping round avatars of a pod's team (design BizPods.html). */
export function TeamAvatars({ team: roles, large }: { team: string[]; large?: boolean }) {
  return (
    <span className={`pod-avatars${large ? ' lg' : ''}`} aria-hidden="true">
      {roles.map((role, i) => (
        <span key={role} className={avatarClass(i)} title={role}>
          {roleInitials(role)}
        </span>
      ))}
    </span>
  );
}

/** Pods (SDD-09 §4.9; designs EngPods.html and BizPods.html). */
export default function Pods() {
  const { view } = useView();
  const eng = view === 'engineer';
  const pods = usePods({ limit: 100 });
  if (!eng) return <BusinessPods pods={pods} />;
  return (
    <div className="pb-56">
      <TitleBand
        docTitle="Pods"
        title="Pods"
        sub="Forward-deployed engineering teams, the roles in each, and the AI Skill Library skills they use."
      />

      <section className="tm-wrap pt-16">
        <Section query={pods} skeleton={<SkeletonGrid count={4} height={300} cls="g-380" />}>
          {(p) =>
            p.data.items.length === 0 ? (
              <EmptyState title="No pods are published yet">
                Pods appear here after the next catalogue release.
              </EmptyState>
            ) : (
              <div className="grid g-380">
                {p.data.items.map((pod) => (
                  <article
                    className={`tm-card stack gap-12 pod-eng-card ${podAccentClass(pod.id)}`}
                    key={pod.id}
                  >
                    <h2 className="h2-sm">{pod.name}</h2>
                    {pod.description ? <p className="body text-2 m-0">{pod.description}</p> : null}
                    <div className="stack gap-6">
                      <p className="m-0 small strong text-2">
                        Team · {plural(pod.team.length, 'role', 'roles')}
                      </p>
                      <div className="row gap-6">
                        {pod.team.map((role) => (
                          <span className="eng-chip" key={role}>
                            {role}
                          </span>
                        ))}
                      </div>
                    </div>
                    <div className="stack gap-6">
                      <p className="m-0 small strong text-2">AI Skill Library</p>
                      <div className="row gap-6">
                        {pod.skill_library.skills.map((s) => (
                          <span className="eng-chip mono" key={s}>
                            {s}
                          </span>
                        ))}
                      </div>
                    </div>
                    <Link className="tm-link strong mt-auto" to={`/pods/${pod.id}`}>
                      View pod<span className="sr-only">: {pod.name}</span>
                    </Link>
                  </article>
                ))}
                <article className="tm-card dashed stack gap-12">
                  <div className="row between gap-10">
                    <h2 className="h2-sm">Build your own pod</h2>
                    <Badge tone="input">Phase 3</Badge>
                  </div>
                  <p className="body text-2 m-0">{BUILD_COPY}</p>
                  <Link className="tm-link strong" to="/pods/builder">
                    Preview the builder
                  </Link>
                </article>
              </div>
            )
          }
        </Section>
      </section>
    </div>
  );
}

function PodTile({ pod, n }: { pod: PodCard; n: number }) {
  return (
    <Reveal
      as="article"
      delay={n}
      className={`mk-tile mk-tile-top mk-lift ${podAccentClass(pod.id)}`}
    >
      <div className="pod-tile-photo">
        <img src={podLook(pod.id).photo} alt="" loading="lazy" decoding="async" />
      </div>
      <div className="mk-tile-body">
        <TeamAvatars team={pod.team} />
        <h2 className="mk-tile-h">{pod.name}</h2>
        {pod.description ? <p className="mk-tile-text">{pod.description}</p> : null}
        <p className="m-0 small">
          <span className="text-2">Team:</span> {plural(pod.team.length, 'role', 'roles')} ·{' '}
          <span className="text-2">Solves:</span>{' '}
          {plural(pod.business_problems.length, 'business problem', 'business problems')}
        </p>
        <Link className="mk-more" to={`/pods/${pod.id}`}>
          View pod<span className="sr-only">: {pod.name}</span>
          <ArrowRightIcon />
        </Link>
      </div>
    </Reveal>
  );
}

/** Pods, Business view (design BizPods.html): photo hero, photo-topped pod cards, CTA band. */
function BusinessPods({ pods }: { pods: ReturnType<typeof usePods> }) {
  const items = pods.data?.data.items ?? [];
  const first = items[0];
  const talk = pilotHref('About the pods') ?? '/get-started';
  return (
    <div className="marketing">
      <MkHero
        docTitle="Pods"
        kicker="Pods"
        title="Forward-deployed AI engineering teams"
        lead="Each pod is a Truminds engineering team that works inside your organisation, backed by reusable skills from the Truminds AI Skill Library."
        actions={
          <>
            {first ? (
              <Link className="tm-btn btn-accent mk-btn-lg" to={`/pods/${first.id}`}>
                See a pod <ArrowRightIcon />
              </Link>
            ) : null}
            <Link className="tm-btn btn-on-dark mk-btn-lg" to="/insights">
              Open capability map
            </Link>
          </>
        }
        media={
          <MkPhoto
            src={team}
            float={
              first ? (
                <>
                  <span className="mk-float-label">{first.name}</span>
                  <TeamAvatars team={first.team} large />
                  <span className="small">
                    {plural(first.team.length, 'role', 'roles')} · AI Skill Library built in
                  </span>
                </>
              ) : undefined
            }
          />
        }
      />

      <section className="mk-section" aria-labelledby="pods-all">
        <div className="tm-wrap">
          <MkHead
            id="pods-all"
            kicker={items.length ? `${countWord(items.length)} pods` : 'Pods'}
            title="Pick the team for the problem"
          />
          <div className="mk-section-body">
            <Section query={pods} skeleton={<SkeletonGrid count={4} height={300} cls="g-380" />}>
              {(p) => (
                <div className="mk-grid-fill wide">
                  {p.data.items.length === 0 ? (
                    <EmptyState title="No pods are published yet">
                      Pods appear here after the next catalogue release.
                    </EmptyState>
                  ) : null}
                  {p.data.items.map((pod, n) => (
                    <PodTile key={pod.id} pod={pod} n={n} />
                  ))}
                  <Reveal as="article" className="mk-tile mk-dashed">
                    <BrandMark size={40} />
                    <div className="row gap-8">
                      <h2 className="mk-tile-h">Build your own pod</h2>
                      <Badge tone="input">Phase 3</Badge>
                    </div>
                    <p className="mk-tile-text">{BUILD_COPY}</p>
                    <Link className="mk-more" to="/pods/builder">
                      Preview the builder <ArrowRightIcon />
                    </Link>
                  </Reveal>
                </div>
              )}
            </Section>
          </div>
        </div>
      </section>

      <MkCtaBand
        id="pods-cta"
        title="Not sure which pod fits?"
        sub="Start from the business problem. Each pod lists the problems it solves."
        actions={
          <>
            {talk.startsWith('mailto:') ? (
              <a className="tm-btn btn-accent mk-btn-lg" href={talk}>
                Talk to us <ArrowRightIcon />
              </a>
            ) : (
              <Link className="tm-btn btn-accent mk-btn-lg" to={talk}>
                Talk to us <ArrowRightIcon />
              </Link>
            )}
            <Link className="tm-btn btn-on-dark mk-btn-lg" to="/insights">
              Open capability map
            </Link>
          </>
        }
      />
    </div>
  );
}
