import { Link } from 'react-router-dom';
import planning from '../assets/photos/planning.jpg';
import { useView } from '../app/ViewContext';
import { ArrowRightIcon, BlockIcon, CheckIcon } from '../components/Icons';
import { MkCtaBand, MkHead, MkHero, MkPhoto } from '../components/Marketing';
import { Reveal } from '../components/Motion';
import { CodeChip } from '../components/CodeChip';
import { TitleBand } from '../components/TitleBand';
import { Badge, StatusBadge } from '../components/StatusBadge';
import { FLOW, OUTCOMES, STEPS, WHERE } from '../content/how-it-works';
import { OUTCOME } from '../lib/status';

/** How it works (board HowItWorks; SDD-09 §4.5). Static content; no data API besides /v1/me. */
export default function HowItWorks() {
  const { view } = useView();
  const eng = view === 'engineer';
  if (!eng) return <BusinessHowItWorks />;
  return (
    <div className="pb-56">
      <TitleBand
        docTitle="How it works"
        title="From a client ticket to a reviewed pull request"
        sub="AI does the work one step at a time, every step is checked, and people make the decisions."
      />

      <section className="tm-wrap pt-28" aria-labelledby="hiw-steps">
        <h2 className="h2-md" id="hiw-steps">
          Seven steps, end to end
        </h2>
        <ol className="plain-list stack gap-14 mt-16">
          {STEPS.map((s, i) => (
            <li
              key={s.title}
              className="tm-card row align-start gap-16"
              style={{ flexWrap: 'nowrap' }}
            >
              <span className={`num ${i === 3 ? 'accent' : ''}`} aria-hidden="true">
                {i + 1}
              </span>
              <div className="stack gap-10" style={{ flex: 1, minWidth: 0 }}>
                <div className="row gap-10">
                  <h3 className="h3">
                    <span className="sr-only">Step {i + 1}: </span>
                    {s.title}
                  </h3>
                  <Badge>{s.who}</Badge>
                </div>
                <p className="body text-2 m-0">{s.desc}</p>
                <span className="sr-only">You run or see:</span>
                {s.commands.map((c) => (
                  <CodeChip key={c} code={c} />
                ))}
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="tm-wrap pt-36" aria-labelledby="hiw-quality">
        <div className="row between align-end gap-12">
          <h2 className="h2-md" id="hiw-quality">
            What the harness can decide after each step
          </h2>
          <p className="small text-2 m-0">
            Code decides, not the AI. Confidence (High, Medium, Low) decides how much needs a
            person.
          </p>
        </div>
        <div className="grid g-240 mt-16">
          {OUTCOMES.map((o) => (
            <div className="tm-card stack gap-8" key={o.outcome}>
              <StatusBadge status={OUTCOME[o.outcome]} />
              <p className="body text-2 m-0">{o.text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="tm-wrap pt-36" aria-labelledby="hiw-where">
        <h2 className="h2-md" id="hiw-where">
          Where things live
        </h2>
        <div className="grid g-280 mt-16">
          {WHERE.map((w) => (
            <div className="tm-card stack gap-8" key={w.title}>
              <h3 className="h3">{w.title}</h3>
              <p className="body text-2 m-0">{w.text}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

/** How it works, Business view (design BizHowItWorks.html). Same content module as before. */
function BusinessHowItWorks() {
  const glance = FLOW.slice(0, 4).map((f) => f.title.replace(/^\d+ · /, ''));
  const whereIcon = ['person', 'workflows', 'pods'] as const;
  return (
    <div className="marketing">
      <MkHero
        docTitle="How it works"
        kicker="How it works"
        title="From a client ticket to a reviewed pull request"
        lead="AI does the work one step at a time, every step is checked, and people make the decisions."
        actions={
          <>
            <Link className="tm-btn btn-accent mk-btn-lg" to="/pods">
              Explore pods <ArrowRightIcon />
            </Link>
            <Link className="tm-btn btn-on-dark mk-btn-lg" to="/get-started">
              Take it to a client
            </Link>
          </>
        }
        media={
          <MkPhoto
            src={planning}
            float={
              <>
                <span className="mk-float-label">{STEPS.length} steps</span>
                {glance.map((g, i) => (
                  <span className="mk-float-row" key={g}>
                    <span className="mk-float-n">{i + 1}</span>
                    {g}
                  </span>
                ))}
              </>
            }
          />
        }
      />

      <section className="mk-section" aria-labelledby="hiw-flow">
        <div className="tm-wrap">
          <MkHead
            id="hiw-flow"
            kicker="The flow"
            title="Seven steps, end to end"
            sub="The same flow for greenfield and brownfield work, in any domain."
          />
          <ol className="mk-flow">
            {STEPS.map((s, i) => (
              <Reveal as="li" key={s.title} delay={i}>
                <div className="mk-flow-rail" aria-hidden="true">
                  <span className={`mk-flow-n${FLOW[i]?.highlight ? ' hl' : ''}`}>{i + 1}</span>
                  {i < STEPS.length - 1 ? <span className="mk-flow-line" /> : null}
                </div>
                <div className="mk-flow-body">
                  <div className="row gap-10">
                    <span className="mk-flow-step" aria-hidden="true">
                      Step {i + 1}
                    </span>
                    <span className="mk-who">{s.who}</span>
                  </div>
                  <h3 className="mk-flow-h">
                    <span className="sr-only">Step {i + 1}: </span>
                    {s.title}
                  </h3>
                  <p className="mk-flow-text">{s.desc}</p>
                  <div className="mk-client-note">
                    <CheckIcon size={16} />
                    <p>
                      <strong className="strong">For the client:</strong> {s.client}
                    </p>
                  </div>
                </div>
              </Reveal>
            ))}
          </ol>
        </div>
      </section>

      <section className="mk-section mk-tint" aria-labelledby="hiw-quality">
        <div className="tm-wrap mk-split">
          <MkHead
            id="hiw-quality"
            kicker="Quality harness"
            title="Code decides, not the AI"
            sub="After every step the harness picks one outcome. Confidence (High, Medium, Low) decides how much needs a person."
          />
          <ul className="plain-list mk-grid-2">
            {OUTCOMES.map((o, i) => (
              <Reveal as="li" className="mk-tile mk-lift" key={o.outcome} delay={i}>
                <span>
                  <StatusBadge status={OUTCOME[o.outcome]} />
                </span>
                <p className="mk-tile-text">{o.text}</p>
              </Reveal>
            ))}
          </ul>
        </div>
      </section>

      <section className="mk-section" aria-labelledby="hiw-where">
        <div className="tm-wrap">
          <MkHead id="hiw-where" center kicker="Trust" title="Client code stays where it belongs" />
          <ul className="plain-list mk-grid-auto mk-section-body">
            {WHERE.map((w, i) => (
              <Reveal as="li" className="mk-tile mk-lift" key={w.title} delay={i}>
                <span className={`mk-square mk-sq-${i % 4}`} aria-hidden="true">
                  <BlockIcon kind={whereIcon[i] ?? 'pods'} />
                </span>
                <h3 className="mk-tile-h sm">{w.title}</h3>
                <p className="mk-tile-text">{w.text}</p>
              </Reveal>
            ))}
          </ul>
        </div>
      </section>

      <MkCtaBand
        id="hiw-cta"
        title="Ready to propose a pod?"
        sub="Pick the pod that fits the engagement and share its one-pager."
        actions={
          <>
            <Link className="tm-btn btn-accent mk-btn-lg" to="/pods">
              Explore pods <ArrowRightIcon />
            </Link>
            <Link className="tm-btn btn-on-dark mk-btn-lg" to="/get-started">
              Get started
            </Link>
          </>
        }
      />
    </div>
  );
}
