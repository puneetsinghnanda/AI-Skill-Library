import { Link } from 'react-router-dom';
import { usePodMetrics, usePods } from '../api/queries';
import type { PodCard, PodMetrics } from '../api/types';
import { useView } from '../app/ViewContext';
import aiteam from '../assets/photos/aiteam.jpg';
import { BrandMark } from '../components/BrandMark';
import { ArrowRightIcon } from '../components/Icons';
import { MkAvatar, MkCtaBand, MkHero, MkPhoto, initials } from '../components/Marketing';
import { Reveal } from '../components/Motion';
import { TitleBand } from '../components/TitleBand';
import { EmptyState, Section, SkeletonGrid } from '../components/States';
import { Badge, StatusBadge } from '../components/StatusBadge';
import { percent } from '../lib/format';
import { podStatus } from '../lib/status';

function passText(m: PodMetrics | undefined): string {
  if (!m) return '…';
  if (m.status === 'no_data') return 'Not enough runs yet';
  return percent(m.first_try_pass) ?? 'No data yet';
}

/** Business track record on a card. Viewer-only callers get it on the card (SDD-10 §6.1); other
 * roles fetch E10 for it. */
function CardPass({ pod }: { pod: PodCard }) {
  const metrics = usePodMetrics(pod.id, 'all', pod.metrics === undefined);
  return <>{passText(pod.metrics ?? metrics.data?.data)}</>;
}

/** Pods (board Pods; SDD-09 §4.9). */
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
        sub="Ready-made delivery teams: AI agents for each role, the workflows they run, and the people accountable."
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
                  <article className="tm-card stack gap-12" key={pod.id}>
                    <div className="row between gap-10">
                      <h2 className="h2-sm">{pod.title}</h2>
                      <StatusBadge status={podStatus(pod.status)} />
                    </div>
                    {pod.summary ? <p className="body text-2 m-0">{pod.summary}</p> : null}
                    <div className="stack gap-6">
                      <p className="m-0 small strong text-2">AI agents</p>
                      <div className="row gap-6">
                        {pod.agents.map((a) => (
                          <span className="eng-chip" key={a}>
                            {a}
                          </span>
                        ))}
                      </div>
                    </div>
                    <div className="stack gap-6">
                      <p className="m-0 small strong text-2">
                        Workflows
                        {pod.skill_count !== undefined
                          ? ` · ${pod.skill_count} ${pod.skill_count === 1 ? 'skill' : 'skills'}`
                          : null}
                      </p>
                      <div className="row gap-6">
                        {(pod.workflows ?? []).map((w) => (
                          <span className="eng-chip mono" key={w}>
                            {w}
                          </span>
                        ))}
                      </div>
                    </div>
                    {pod.people.filter(Boolean).length ? (
                      <p className="m-0 body">
                        <strong className="strong">Accountable:</strong>{' '}
                        <span className="text-2">{pod.people.filter(Boolean).join(', ')}</span>
                      </p>
                    ) : null}
                    <Link className="tm-link strong mt-auto" to={`/pods/${pod.id}`}>
                      View pod<span className="sr-only">: {pod.title}</span>
                    </Link>
                  </article>
                ))}
                <article className="tm-card dashed stack gap-12">
                  <div className="row between gap-10">
                    <h2 className="h2-sm">Build your own pod</h2>
                    <Badge tone="input">Phase 3</Badge>
                  </div>
                  <p className="body text-2 m-0">
                    Assemble agents and workflows into a custom pod for a client. Coming after
                    Release 1 usage data.
                  </p>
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

/** Pods, Business view (design BizPods.html): photo hero, colour-topped pod cards, CTA band. */
function BusinessPods({ pods }: { pods: ReturnType<typeof usePods> }) {
  const first = pods.data?.data.items[0];
  return (
    <div className="marketing">
      <MkHero
        docTitle="Pods"
        kicker="Pods"
        title="Ready-made AI delivery teams"
        lead="AI agents for each role, the workflows they run, and the people who stay accountable. Propose one in your next engagement."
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
            src={aiteam}
            float={
              first ? (
                <>
                  <span className="mk-float-label">{first.title}</span>
                  <span className="row gap-8">
                    {first.agents.map((a, i) => (
                      <span key={a} className={`mk-square mk-tone-${i % 4}`}>
                        {first.code[i] ?? initials(a)}
                      </span>
                    ))}
                  </span>
                  <span className="small">
                    {first.agents.length} AI {first.agents.length === 1 ? 'agent' : 'agents'}
                    {first.people.filter(Boolean).length
                      ? ` · ${first.people.filter(Boolean).length} people accountable`
                      : ''}
                  </span>
                </>
              ) : undefined
            }
          />
        }
      />

      <section className="mk-section" aria-label="All pods">
        <div className="tm-wrap">
          <Section query={pods} skeleton={<SkeletonGrid count={4} height={300} cls="g-380" />}>
            {(p) => (
              <div className="mk-grid-fill wide">
                {p.data.items.length === 0 ? (
                  <EmptyState title="No pods are published yet">
                    Pods appear here after the next catalogue release.
                  </EmptyState>
                ) : null}
                {p.data.items.map((pod, n) => (
                  <Reveal
                    as="article"
                    key={pod.id}
                    delay={n}
                    className="mk-tile mk-tile-top mk-lift"
                  >
                    <div className={`mk-tile-bar bar-${n % 4}`} />
                    <div className="mk-tile-body">
                      <div className="row between gap-10">
                        <span className="mk-avatars" aria-hidden="true">
                          {pod.agents.map((a, i) => (
                            <MkAvatar
                              key={a}
                              label={pod.code[i] ?? initials(a)}
                              tone={i}
                              title={a}
                            />
                          ))}
                        </span>
                        <StatusBadge status={podStatus(pod.status)} />
                      </div>
                      <h2 className="mk-tile-h">{pod.title}</h2>
                      {pod.summary ? <p className="mk-tile-text">{pod.summary}</p> : null}
                      <p className="m-0 small">
                        <span className="text-2">Agents: </span>
                        {pod.agents.join(', ')}
                      </p>
                      <dl className="mk-kv">
                        {pod.best_for ? (
                          <div>
                            <dt>Best for</dt>
                            <dd>{pod.best_for}</dd>
                          </div>
                        ) : null}
                        <div>
                          <dt>First-try pass</dt>
                          <dd>
                            <CardPass pod={pod} />
                          </dd>
                        </div>
                      </dl>
                      {pod.people.filter(Boolean).length ? (
                        <p className="m-0 small text-2">
                          People accountable: {pod.people.filter(Boolean).join(', ')}
                        </p>
                      ) : null}
                      <Link className="mk-more" to={`/pods/${pod.id}`}>
                        View pod<span className="sr-only">: {pod.title}</span>
                        <ArrowRightIcon />
                      </Link>
                    </div>
                  </Reveal>
                ))}
                <Reveal as="article" className="mk-tile mk-dashed">
                  <BrandMark size={40} />
                  <div className="row gap-8">
                    <h2 className="mk-tile-h">Build your own pod</h2>
                    <Badge tone="input">Phase 3</Badge>
                  </div>
                  <p className="mk-tile-text">
                    Assemble agents and workflows into a custom pod for a client. Coming after
                    Release 1 usage data.
                  </p>
                  <Link className="mk-more" to="/pods/builder">
                    Preview the builder <ArrowRightIcon />
                  </Link>
                </Reveal>
              </div>
            )}
          </Section>
        </div>
      </section>

      <MkCtaBand
        id="pods-cta"
        title="Not sure which pod fits?"
        sub="Share the capability map with the client and pick the pod together."
        actions={
          <>
            <Link className="tm-btn btn-accent mk-btn-lg" to="/insights">
              Open capability map <ArrowRightIcon />
            </Link>
            <Link className="tm-btn btn-on-dark mk-btn-lg" to="/how-it-works">
              How it works
            </Link>
          </>
        }
      />
    </div>
  );
}
