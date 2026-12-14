import { useEffect, useId, useState, type KeyboardEvent } from 'react';
import { Link } from 'react-router-dom';
import { useBusiness, usePods, useSummary } from '../api/queries';
import type { PodCard } from '../api/types';
import { PageTitle } from '../components/Heading';
import team from '../assets/photos/team.jpg';
import { CheckIcon } from '../components/Icons';
import { MkCtaBand, MkPhoto } from '../components/Marketing';
import { CountUp, Reveal, reducedMotion } from '../components/Motion';
import { Section, SkeletonGrid } from '../components/States';
import { Badge } from '../components/StatusBadge';
import { pilotHref } from '../config/env';
import {
  HOME_PROBLEMS,
  avatarClass,
  podAccentClass,
  podLook,
  roleInitials,
  skillSummaryShort,
} from '../content/pods';
import { count, humanize, percent } from '../lib/format';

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
    d: 'Choose the forward-deployed team for your problem, backed by reusable AI skills.',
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
      {/* Every word sits in one grid cell, so the slot is as wide as the longest
          word and the prefix stays put when the word changes. */}
      <span className="mk-rotate-slot" aria-hidden="true">
        {ROTATING.map((w, n) => (
          <span key={n === i ? `on-${i}` : w} className="mk-rotate-word" hidden={n !== i}>
            {w}
          </span>
        ))}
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
      <div className="mk-product-frame">
        <div className="mk-product-card">
          <div className="mk-product-bar">
            <span className="mk-dot coral" />
            <span className="mk-dot yellow" />
            <span className="mk-dot green" />
            <span className="mk-product-name">Change request · from ticket to pull request</span>
            <span className="mk-illustrative">Illustrative</span>
          </div>
          <div className="mk-product-body">
            <div className="mk-track">
              <span className="mk-traveller" />
              <ol className="mk-pipeline">
                {PIPELINE.map((p, n) => (
                  <li key={p} style={{ animationDelay: `${n * 1.2 - 0.7}s` }}>
                    <span className="mk-pipe-n">{n + 1}</span>
                  </li>
                ))}
              </ol>
            </div>
            <div className="mk-pipe-labels">
              {PIPELINE.map((p) => (
                <span key={p}>{p}</span>
              ))}
            </div>
            <div className="mk-product-rows">
              <div>
                <span className="l">Checks</span>
                <span className="v green">Passed at every step</span>
              </div>
              <div>
                <span className="l">Design gate</span>
                <span className="v">Approved by your tech lead</span>
              </div>
              <div>
                <span className="l">Pull request</span>
                <span className="v yellow">Waiting for your review</span>
              </div>
            </div>
          </div>
        </div>
      </div>
      <span className="mk-chip mk-chip-a">
        <span className="mk-chip-ico green">
          <CheckIcon size={12} />
        </span>
        Threat model checked
      </span>
      <span className="mk-chip mk-chip-b">
        <span className="mk-chip-ico coral">?</span>
        Question sent to your product owner
      </span>
    </div>
  );
}

/** Pods tab switcher over the pods the page already loads, in catalogue order. */
function PodTabs({ items, talk }: { items: PodCard[]; talk: (p: PodCard) => string }) {
  const [sel, setSel] = useState(0);
  const base = useId();
  const pod = items[sel] ?? items[0];
  function onKey(e: KeyboardEvent<HTMLButtonElement>) {
    const last = items.length - 1;
    const next =
      e.key === 'ArrowRight'
        ? (sel + 1) % items.length
        : e.key === 'ArrowLeft'
          ? (sel + last) % items.length
          : e.key === 'Home'
            ? 0
            : e.key === 'End'
              ? last
              : null;
    if (next === null) return;
    e.preventDefault();
    setSel(next);
    document.getElementById(`${base}-t${next}`)?.focus();
  }
  if (!pod) return null;
  const external = talk(pod).startsWith('mailto:');
  const more = pod.business_problems.length - HOME_PROBLEMS;
  const skills = skillSummaryShort(pod.skill_library.summary);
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
            {p.short_name}
          </button>
        ))}
      </div>
      <div
        className={`mk-pod-card on-dark ${podAccentClass(pod.id)}`}
        role="tabpanel"
        id={`${base}-p`}
        aria-labelledby={`${base}-t${sel}`}
      >
        <span className="mk-pod-glow" aria-hidden="true" />
        <div className="mk-pod-text-col">
          <h3 className="mk-pod-title">{pod.name}</h3>
          {pod.description ? <p className="mk-pod-text">{pod.description}</p> : null}
          <ul className="plain-list row gap-10" aria-label="Roles in the pod">
            {pod.team.map((role, i) => (
              <li key={role} className="pod-role-chip">
                <span className={avatarClass(i, true)} aria-hidden="true">
                  {roleInitials(role)}
                </span>
                {role}
              </li>
            ))}
          </ul>
          {skills ? (
            <p className="pod-skill-line">
              <strong>Truminds AI Skill Library:</strong> {skills}
            </p>
          ) : null}
          {pod.business_problems.length ? (
            <div className="pod-problems-mini">
              <p className="kicker-line" id={`${base}-pr`}>
                PROBLEMS IT SOLVES
              </p>
              <ul className="plain-list stack gap-8" aria-labelledby={`${base}-pr`}>
                {pod.business_problems.slice(0, HOME_PROBLEMS).map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
              {more > 0 ? <p className="more">+ {more} more</p> : null}
            </div>
          ) : null}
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
              View pod<span className="sr-only">: {pod.name}</span>
            </Link>
          </div>
        </div>
        <div className="mk-pod-photo">
          <img src={podLook(pod.id).photo} alt="" loading="lazy" decoding="async" />
        </div>
      </div>
    </>
  );
}

function BigStat({ value, label, tone }: { value: string | null; label: string; tone: number }) {
  return (
    <div className={`mk-bigstat c${tone}`}>
      <p className="mk-bigstat-n">
        {value === null ? 'No data yet' : <CountUp value={value} whenVisible />}
      </p>
      <p className="mk-bigstat-l">{label}</p>
    </div>
  );
}

/**
 * Home: Business, the marketing site (redesign spec §6, design Main.html; SDD-09 §4.3).
 * Class A data only, from the same three queries as before.
 */
export default function HomeBusiness() {
  const summary = useSummary();
  const business = useBusiness('90d');
  const pods = usePods({ limit: 5 });
  const pilot = pilotHref('Request a pilot: AI-augmented pod');
  // "Book a demo" has no target of its own: the pilot contact if configured, else Get started.
  const demo = pilotHref('Book a demo: AI-augmented pod');
  const talk = (p: PodCard) => pilotHref(`About the ${p.name}`) ?? '/get-started';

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
    <div className="marketing mk-home">
      {/* 1. Hero */}
      <section className="mk-hero mk-home-hero on-dark">
        <span className="mk-glow mk-glow-a" aria-hidden="true" />
        <span className="mk-glow mk-glow-b" aria-hidden="true" />
        <span className="mk-glow mk-glow-c" aria-hidden="true" />
        <span className="mk-grid-bg" aria-hidden="true" />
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
              <span className="mk-h2-accent">Proving it is right is the hard part.</span>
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
          <Reveal className="mk-head-split">
            <div>
              <p className="kicker kicker-teal">How it works</p>
              <h2 className="mk-h2" id="mk-how">
                From ticket to pull request in four moves
              </h2>
            </div>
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
          <div className="mk-pods-head">
            <Reveal className="mk-head center">
              <p className="kicker kicker-coral">AI pods</p>
              <h2 className="mk-h2" id="mk-pods">
                Five teams, one for every kind of problem
              </h2>
              <p className="mk-sub">
                Forward-deployed Truminds engineers in every role, with reusable skills from the
                Truminds AI Skill Library built into how they work.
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
        <div className="tm-wrap mk-trust">
          <div className="mk-shield" aria-hidden="true">
            <span className="ring" />
            <span className="ring r2" />
            <span className="dash" />
            <span className="core">
              <svg
                width={64}
                height={64}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={1.8}
                strokeLinecap="round"
                strokeLinejoin="round"
                focusable="false"
              >
                <path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3z" />
                <path d="M9 12l2 2 4-4" />
              </svg>
            </span>
          </div>
          <div className="stack gap-24">
            <Reveal>
              <p className="kicker">Trust by design</p>
              <h2 className="mk-h2" id="mk-trust">
                Your code stays under your control
              </h2>
            </Reveal>
            <ol className="plain-list stack gap-20">
              {TRUST.map((t, i) => (
                <Reveal as="li" className="mk-trust-item" key={t.t} delay={i + 1}>
                  <span className="mk-trust-n">{i + 1}</span>
                  <div>
                    <h3 className="mk-trust-h">{t.t}</h3>
                    <p className="mk-text">{t.d}</p>
                  </div>
                </Reveal>
              ))}
            </ol>
          </div>
        </div>
      </section>

      {/* 7. Results: the same aggregates as the old "library at a glance" */}
      <section className="mk-section" aria-labelledby="mk-results">
        <div className="tm-wrap">
          <Reveal className="mk-head center">
            <p className="kicker kicker-green">Results so far</p>
            <h2 className="mk-h2" id="mk-results">
              Measured, not promised
            </h2>
          </Reveal>
          <div className="mk-grid-4 mk-stats">
            <Section query={summary} skeleton={<SkeletonGrid count={2} />}>
              {(s) => (
                <>
                  <BigStat
                    tone={0}
                    value={count(s.data.skills_in_production)}
                    label={`AI skills in production, across ${s.data.roles_covered} roles and ${s.data.phases_covered} SDLC phases`}
                  />
                  <BigStat
                    tone={1}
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
                    tone={2}
                    value={percent(b.data.first_try_pass.value)}
                    label="of outputs pass every check first time"
                  />
                  <BigStat
                    tone={3}
                    value={count(b.data.prs_delivered.value)}
                    label="pull requests reviewed and merged by people, last 90 days"
                  />
                </>
              )}
            </Section>
          </div>
          <p className="small text-2 mt-16 mk-center-text">
            Aggregates from the Insights service. No client names, tickets or repositories.
          </p>
        </div>
      </section>

      {/* Find skills by role (role tiles, domains) */}
      <section className="mk-section mk-tint" aria-labelledby="mk-roles">
        <div className="tm-wrap">
          <p className="kicker">Explore</p>
          <h2 className="mk-h2" id="mk-roles">
            Find skills by role
          </h2>
          <p className="mk-sub">Pick a role to see its skills.</p>
          <Section query={summary} skeleton={<SkeletonGrid count={8} height={72} cls="g-260" />}>
            {(s) => (
              <>
                <ul className="plain-list grid g-260 mt-24">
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
      <section className="mk-section mk-warm" aria-labelledby="mk-built">
        <div className="tm-wrap mk-split">
          <Reveal className="mk-built-photo">
            <MkPhoto src={team} alt="Truminds engineers" height={460} />
            <div className="mk-since" aria-hidden="true">
              <p className="n">Since 2018</p>
              <p className="l">engineering for the connected world</p>
            </div>
          </Reveal>
          <Reveal delay={1} className="stack gap-20">
            <p className="kicker kicker-coral">Built by Truminds</p>
            <h2 className="mk-h2 m-0" id="mk-built">
              Engineers who ship, with AI that is held to account
            </h2>
            <p className="mk-sub m-0">
              Our pods come from the same teams that build AI/ML, IoT, cloud, 5G and embedded
              products for clients worldwide.
            </p>
            <ul className="plain-list row gap-8" aria-label="Engineering capabilities">
              {CAPABILITIES.map((c) => (
                <li key={c} className="mk-cap">
                  {c}
                </li>
              ))}
            </ul>
          </Reveal>
        </div>
      </section>

      {/* 9. CTA band */}
      <MkCtaBand
        id="mk-contact"
        title="Bring AI-augmented delivery to your next release"
        sub="See a pod run on a change request like yours, and agree a pilot with clear checks and clear owners."
        actions={
          <>
            {demoBtn('tm-btn btn-accent mk-btn-lg')}
            <Link className="tm-btn btn-on-dark mk-btn-lg" to="/insights">
              Open capability map
            </Link>
            {pilot ? (
              <a className="tm-btn btn-on-dark mk-btn-lg" href={pilot}>
                Request a pilot
              </a>
            ) : null}
          </>
        }
      />
    </div>
  );
}
