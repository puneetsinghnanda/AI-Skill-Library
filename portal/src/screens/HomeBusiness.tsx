import { useEffect, useId, useState, type FormEvent, type KeyboardEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useBusiness, usePods, useSummary } from '../api/queries';
import type { PodCard } from '../api/types';
import { PageTitle } from '../components/Heading';
import { SearchIcon } from '../components/Icons';
import { CountUp, Reveal, reducedMotion } from '../components/Motion';
import { Section, SkeletonGrid } from '../components/States';
import { Badge, StatusBadge } from '../components/StatusBadge';
import { pilotHref } from '../config/env';
import { count, humanize, percent } from '../lib/format';
import { podStatus } from '../lib/status';

/* Marketing copy from the design (Main.html). Copy only: every number below comes from the API. */
const ROTATING = ['requirements', 'design', 'code', 'tests', 'security'];
const PIPELINE = ['Requirements', 'Stories', 'Design', 'Code', 'Tests', 'Pull request'];
const PROBLEMS = [
  {
    t: 'Plausible is not proven',
    d: 'AI output looks right until it meets your real modules, APIs and data. Our harness checks it against your system, with citations.',
  },
  {
    t: 'Guesses become defects',
    d: 'When a requirement is unclear, the pod stops and asks your product owner. Nothing is guessed.',
  },
  {
    t: 'Audits need evidence',
    d: 'Every pull request carries the signed record of every check, so reviewers see exactly what was verified.',
  },
];
const MOVES = [
  {
    t: 'Connect your system',
    d: 'We map your code into a signed context pack, after your written consent.',
  },
  {
    t: 'Pick a pod',
    d: 'Choose the team the change needs: AI agents per role, with proven workflows.',
  },
  {
    t: 'Every step checked',
    d: 'Code verifies facts, an AI reviewer checks meaning, and low confidence goes to a person.',
  },
  {
    t: 'Review and merge',
    d: 'You receive a normal pull request with tests and the full check record attached.',
  },
];
const TRUST = [
  {
    t: 'Written consent first',
    d: 'No line of your code is processed until you agree in writing.',
  },
  {
    t: 'Code stays in your repositories',
    d: 'Our dashboards see metadata only: no code, no prompts, no client names.',
  },
  {
    t: 'Nothing merges by itself',
    d: 'A person on your side reviews and merges every pull request.',
  },
];
const CAPABILITIES = ['AI / ML', 'IoT', 'Cloud', '5G and networking', 'Embedded', 'Cybersecurity'];

/** "Checked at every step: <word>" — rotates every 2.2s; static under reduced motion. */
function RotatingWord() {
  const [i, setI] = useState(0);
  useEffect(() => {
    if (reducedMotion()) return undefined;
    const t = window.setInterval(() => setI((n) => (n + 1) % ROTATING.length), 2200);
    return () => window.clearInterval(t);
  }, []);
  return (
    <p className="mk-rotate">
      Checked at every step: <span className="sr-only">{ROTATING.join(', ')}</span>
      <span className="mk-rotate-word" aria-hidden="true" key={i}>
        {ROTATING[i]}
      </span>
    </p>
  );
}

/** The tilted, illustrative product card (no data; labelled as an illustration). */
function PipelineCard() {
  return (
    <div
      className="mk-product"
      aria-label="Illustration: a change request moving from ticket to pull request"
      role="img"
    >
      <div className="mk-product-card">
        <div className="row between gap-8">
          <span className="small strong">Change request · from ticket to pull request</span>
          <span className="mk-illustrative">Illustrative</span>
        </div>
        <ol className="mk-pipeline">
          {PIPELINE.map((p, n) => (
            <li key={p} style={{ animationDelay: `${n * 0.45}s` }}>
              <span className="mk-pipe-n">{n + 1}</span>
              <span className="xsmall">{p}</span>
            </li>
          ))}
        </ol>
        <div className="mk-product-rows">
          <div>
            <span className="xsmall text-2">Checks</span>
            <span className="small strong">Passed at every step</span>
          </div>
          <div>
            <span className="xsmall text-2">Design gate</span>
            <span className="small strong">Approved by your tech lead</span>
          </div>
          <div>
            <span className="xsmall text-2">Pull request</span>
            <span className="small strong">Waiting for your review</span>
          </div>
        </div>
      </div>
      <span className="mk-chip mk-chip-a">Threat model checked</span>
      <span className="mk-chip mk-chip-b">Question sent to your product owner</span>
    </div>
  );
}

/** Pods tab switcher over the featured pods the page already loads. */
function PodTabs({ items, talk }: { items: PodCard[]; talk: (p: PodCard) => string }) {
  const [sel, setSel] = useState(0);
  const base = useId();
  const pod = items[sel] ?? items[0];
  function onKey(e: KeyboardEvent<HTMLButtonElement>) {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    e.preventDefault();
    const next = (sel + (e.key === 'ArrowRight' ? 1 : items.length - 1)) % items.length;
    setSel(next);
    document.getElementById(`${base}-t${next}`)?.focus();
  }
  if (!pod) return null;
  const external = talk(pod).startsWith('mailto:');
  return (
    <>
      <div className="mk-pod-tabs" role="tablist" aria-label="Pods">
        {items.map((p, i) => (
          <button
            key={p.id}
            id={`${base}-t${i}`}
            type="button"
            role="tab"
            aria-selected={i === sel}
            aria-controls={`${base}-p`}
            tabIndex={i === sel ? 0 : -1}
            onClick={() => setSel(i)}
            onKeyDown={onKey}
          >
            {p.title.replace(/ Pod$/, '')}
          </button>
        ))}
      </div>
      <div
        className="mk-pod-card on-dark"
        role="tabpanel"
        id={`${base}-p`}
        aria-labelledby={`${base}-t${sel}`}
      >
        <div className="row gap-10">
          <h3 className="mk-pod-title">{pod.title}</h3>
          <StatusBadge status={podStatus(pod.status)} />
        </div>
        {pod.summary ? <p className="mk-pod-text">{pod.summary}</p> : null}
        <ul className="plain-list row gap-8" aria-label="AI agents in the pod">
          {pod.agents.map((a) => (
            <li key={a} className="mk-agent">
              {a}
            </li>
          ))}
        </ul>
        <div className="row gap-12">
          {external ? (
            <a className="tm-btn btn-accent" href={talk(pod)}>
              Talk to us about this pod
            </a>
          ) : (
            <Link className="tm-btn btn-accent" to={talk(pod)}>
              Talk to us about this pod
            </Link>
          )}
          <Link className="tm-btn btn-on-dark" to={`/pods/${pod.id}`}>
            View pod<span className="sr-only">: {pod.title}</span>
          </Link>
        </div>
      </div>
    </>
  );
}

function BigStat({ value, label }: { value: string | null; label: string }) {
  return (
    <div className="mk-stat">
      <p className="mk-stat-n">
        {value === null ? 'No data yet' : <CountUp value={value} whenVisible />}
      </p>
      <p className="mk-stat-l">{label}</p>
    </div>
  );
}

/**
 * Home: Business, the marketing site (redesign spec §6, design Main.html; SDD-09 §4.3).
 * Class A data only, from the same three queries as before.
 */
export default function HomeBusiness() {
  const navigate = useNavigate();
  const summary = useSummary();
  const business = useBusiness('90d');
  const pods = usePods({ limit: 3, sort: 'featured' });
  const [q, setQ] = useState('');
  const pilot = pilotHref('Request a pilot: AI-augmented pod');
  // "Book a demo" has no target of its own: the pilot contact if configured, else Get started.
  const demo = pilotHref('Book a demo: AI-augmented pod');
  const talk = (p: PodCard) => pilotHref(`About the ${p.title}`) ?? '/get-started';

  function search(e: FormEvent) {
    e.preventDefault();
    navigate(q.trim() ? `/skills?q=${encodeURIComponent(q.trim())}` : '/skills');
  }

  const demoBtn = (cls: string) =>
    demo ? (
      <a className={cls} href={demo}>
        Book a demo
      </a>
    ) : (
      <Link className={cls} to="/get-started">
        Book a demo
      </Link>
    );

  return (
    <div className="marketing">
      {/* 1. Hero */}
      <section className="mk-hero on-dark">
        <span className="mk-glow mk-glow-a" aria-hidden="true" />
        <span className="mk-glow mk-glow-b" aria-hidden="true" />
        <div className="tm-wrap mk-hero-inner">
          <div className="mk-hero-text">
            <span className="mk-pill">AI-augmented delivery teams from Truminds</span>
            <PageTitle title="Home" className="mk-h1">
              AI that delivers.
              <br />
              <span className="mk-h1-accent">People who decide.</span>
            </PageTitle>
            <p className="mk-lead">
              Truminds AI pods take your change requests from ticket to reviewed pull request. Every
              step is checked against your own system. Every decision is made by your people.
            </p>
            <RotatingWord />
            <div className="row gap-12">
              {demoBtn('tm-btn btn-accent mk-btn-lg')}
              <Link className="tm-btn btn-on-dark mk-btn-lg" to="/how-it-works">
                See how it works
              </Link>
            </div>
          </div>
          <PipelineCard />
        </div>
      </section>

      {/* 2. Marquee: roles and SDLC phases from the catalogue summary */}
      <Section query={summary} skeleton={<div className="mk-marquee" />}>
        {(s) => {
          const names = [...s.data.roles.map((r) => r.label), ...s.data.phases.map((p) => p.label)];
          if (!names.length) return null;
          return (
            <div className="mk-marquee">
              <ul className="mk-marquee-track" aria-label="Roles and SDLC phases covered">
                {names.map((n) => (
                  <li key={`a-${n}`}>{n}</li>
                ))}
                {names.map((n) => (
                  <li key={`b-${n}`} aria-hidden="true">
                    {n}
                  </li>
                ))}
              </ul>
            </div>
          );
        }}
      </Section>

      {/* 3. The problem */}
      <section className="mk-section" aria-labelledby="mk-problem">
        <div className="tm-wrap">
          <Reveal>
            <p className="kicker">The problem</p>
            <h2 className="mk-h2" id="mk-problem">
              AI writes code fast.
              <br />
              Proving it is right is the hard part.
            </h2>
          </Reveal>
          <ol className="plain-list mk-grid-3">
            {PROBLEMS.map((p, i) => (
              <Reveal as="li" className="mk-card" key={p.t} delay={i}>
                <span className="mk-num">{String(i + 1).padStart(2, '0')}</span>
                <h3 className="mk-h3">{p.t}</h3>
                <p className="mk-text">{p.d}</p>
              </Reveal>
            ))}
          </ol>
        </div>
      </section>

      {/* 4. How it works */}
      <section className="mk-section mk-tint" aria-labelledby="mk-how">
        <div className="tm-wrap">
          <Reveal>
            <p className="kicker">How it works</p>
            <h2 className="mk-h2" id="mk-how">
              From ticket to pull request in four moves
            </h2>
            <p className="mk-sub">
              The same flow for new features and changes to existing systems, in any technology.
            </p>
          </Reveal>
          <ol className="plain-list mk-grid-4">
            {MOVES.map((m, i) => (
              <Reveal as="li" className="mk-card" key={m.t} delay={i}>
                <span className="mk-step">{i + 1}</span>
                <h3 className="mk-h3">{m.t}</h3>
                <p className="mk-text">{m.d}</p>
              </Reveal>
            ))}
          </ol>
        </div>
      </section>

      {/* 5. Pods */}
      <section className="mk-section" aria-labelledby="mk-pods">
        <div className="tm-wrap">
          <div className="row between align-end gap-16">
            <Reveal>
              <p className="kicker">AI pods</p>
              <h2 className="mk-h2" id="mk-pods">
                A delivery team, ready on day one
              </h2>
              <p className="mk-sub">
                AI agents for each role, the workflows they run, and your people in charge of every
                decision.
              </p>
            </Reveal>
            <Link className="tm-link" to="/pods">
              All pods
            </Link>
          </div>
          <Section query={pods} skeleton={<SkeletonGrid count={1} height={260} />}>
            {(p) =>
              p.data.items.length === 0 ? (
                <p className="body text-2 mt-16">
                  No pods are published yet. Check back after the next catalogue release.
                </p>
              ) : (
                <PodTabs items={p.data.items} talk={talk} />
              )
            }
          </Section>
        </div>
      </section>

      {/* 6. Trust */}
      <section className="mk-section mk-dark on-dark" aria-labelledby="mk-trust">
        <div className="tm-wrap">
          <Reveal>
            <p className="kicker">Trust by design</p>
            <h2 className="mk-h2" id="mk-trust">
              Your code stays under your control
            </h2>
          </Reveal>
          <ol className="plain-list mk-grid-3">
            {TRUST.map((t, i) => (
              <Reveal as="li" className="mk-dark-card" key={t.t} delay={i}>
                <span className="mk-step">{i + 1}</span>
                <h3 className="mk-h3">{t.t}</h3>
                <p className="mk-text">{t.d}</p>
              </Reveal>
            ))}
          </ol>
        </div>
      </section>

      {/* 7. Results: the same aggregates as the old "library at a glance" */}
      <section className="mk-section" aria-labelledby="mk-results">
        <div className="tm-wrap">
          <Reveal>
            <p className="kicker">Results so far</p>
            <h2 className="mk-h2" id="mk-results">
              Measured, not promised
            </h2>
          </Reveal>
          <div className="mk-grid-4 mk-stats">
            <Section query={summary} skeleton={<SkeletonGrid count={2} />}>
              {(s) => (
                <>
                  <BigStat
                    value={count(s.data.skills_in_production)}
                    label={`AI skills in production, across ${s.data.roles_covered} roles and ${s.data.phases_covered} SDLC phases`}
                  />
                  <BigStat
                    value={count(s.data.pods_ready)}
                    label="ready-made AI-augmented delivery teams"
                  />
                </>
              )}
            </Section>
            <Section query={business} skeleton={<SkeletonGrid count={2} />}>
              {(b) => (
                <>
                  <BigStat
                    value={percent(b.data.first_try_pass.value)}
                    label="of outputs pass every check first time"
                  />
                  <BigStat
                    value={count(b.data.prs_delivered.value)}
                    label="pull requests reviewed and merged by people, last 90 days"
                  />
                </>
              )}
            </Section>
          </div>
          <p className="small text-2 mt-16">
            Aggregates from the Insights service. No client names, tickets or repositories.
          </p>
        </div>
      </section>

      {/* Find skills by role (kept: search, role tiles, domains) */}
      <section className="mk-section mk-tint" aria-labelledby="mk-roles">
        <div className="tm-wrap">
          <p className="kicker">Explore</p>
          <h2 className="mk-h2" id="mk-roles">
            Find skills by role
          </h2>
          <p className="mk-sub">
            Pick a role to see its skills, or search by task, SDLC phase or domain.
          </p>
          <form
            role="search"
            aria-label="Search skills by task"
            onSubmit={search}
            className="mt-24"
          >
            <label className="search-large">
              <SearchIcon size={18} />
              <span className="sr-only">Search skills</span>
              <input
                type="search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder='Try "threat model", "test plan", "QA", "estimate"'
              />
            </label>
          </form>
          <Section query={summary} skeleton={<SkeletonGrid count={8} height={72} cls="g-260" />}>
            {(s) => (
              <>
                <ul className="plain-list grid g-260 mt-16">
                  {s.data.roles.map((r) => (
                    <li key={r.id}>
                      <Link
                        to={`/skills?role=${encodeURIComponent(r.id)}`}
                        className="tm-card role-tile"
                      >
                        <span className="tm-icon navy" aria-hidden="true">
                          {r.code}
                        </span>
                        <span className="stack gap-4">
                          <span className="strong">{r.label}</span>
                          <span className="small text-2">
                            {r.skills_production === 1
                              ? '1 skill'
                              : `${r.skills_production} skills`}
                            {r.skills_pilot ? ` · ${r.skills_pilot} in pilot` : ''}
                          </span>
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
                {s.data.domains.length > 0 ? (
                  <div className="row gap-8 mt-20">
                    <span className="body text-2 strong">Works in any domain:</span>
                    {s.data.domains.map((d) => (
                      <Badge key={d}>{humanize(d)}</Badge>
                    ))}
                  </div>
                ) : null}
              </>
            )}
          </Section>
        </div>
      </section>

      {/* 8. Built by Truminds */}
      <section className="mk-section" aria-labelledby="mk-built">
        <div className="tm-wrap">
          <p className="kicker">Built by Truminds</p>
          <h2 className="mk-h2" id="mk-built">
            Engineers who ship, with AI that is held to account
          </h2>
          <p className="mk-sub">
            Our pods come from the same teams that build AI/ML, IoT, cloud, 5G and embedded products
            for clients worldwide.
          </p>
          <ul className="plain-list row gap-8 mt-20" aria-label="Engineering capabilities">
            {CAPABILITIES.map((c) => (
              <li key={c} className="mk-cap">
                {c}
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* 9. CTA band */}
      <section className="mk-section">
        <div className="tm-wrap">
          <div className="mk-cta">
            <div className="stack gap-8">
              <h2 className="mk-h2 m-0">Bring an AI-augmented pod to your next engagement</h2>
              <p className="mk-sub m-0">
                Share the capability map with a client, or ask the AI practice to scope a pilot.
              </p>
            </div>
            <div className="row gap-12">
              {demoBtn('tm-btn btn-accent')}
              <Link className="tm-btn btn-secondary" to="/insights">
                Open capability map
              </Link>
              {pilot ? (
                <a className="tm-btn btn-secondary" href={pilot}>
                  Request a pilot
                </a>
              ) : null}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
