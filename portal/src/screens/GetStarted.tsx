import { Link } from 'react-router-dom';
import handshake from '../assets/photos/handshake.jpg';
import team from '../assets/photos/team.jpg';
import type { Release } from '../api/types';
import { ArrowRightIcon, BlockIcon, CheckIcon } from '../components/Icons';
import { MkHero, MkPhoto } from '../components/Marketing';
import { Reveal } from '../components/Motion';
import { useReleases } from '../api/queries';
import { useView } from '../app/ViewContext';
import { CodeChip } from '../components/CodeChip';
import { PageTitle } from '../components/Heading';
import { Badge } from '../components/StatusBadge';
import { env } from '../config/env';
import {
  BEFORE_YOU_START,
  BUSINESS_STEPS,
  developmentSeatCommands,
  engineerSteps,
} from '../content/get-started';

/** Get started (board GetStarted; SDD-09 §4.8). Static, plus the current plugin version. */
export default function GetStarted() {
  const { view } = useView();
  const eng = view === 'engineer';
  const releases = useReleases(1);
  const latest = releases.data?.data.items[0] ?? null;
  const steps = engineerSteps(latest?.plugin_version ?? null);
  if (!eng) return <BusinessGetStarted latest={latest} />;
  return (
    <div className="pb-56">
      <section className="band-primary on-primary">
        <div className="tm-wrap row between gap-24" style={{ paddingTop: 48, paddingBottom: 48 }}>
          <div style={{ flex: '1 1 560px', minWidth: 0 }}>
            <p className="tm-eyebrow">Get started</p>
            <PageTitle title="Get started" className="page-h1">
              {eng
                ? 'Install tsl and start your first run'
                : 'Use the library in your next engagement'}
            </PageTitle>
            <p className="hero-lead mt-12" style={{ maxWidth: 720, fontSize: 16 }}>
              {eng
                ? 'Five steps on your company laptop and Claude seat. The Truminds plugin is already installed for you.'
                : 'How sales and business units take AI-augmented delivery to clients.'}
            </p>
          </div>
          <div
            className="tm-card stack gap-10"
            style={{ flex: '0 1 420px', color: 'var(--tm-text)' }}
          >
            <p className="m-0 small strong text-2">Skill Library repository</p>
            <p className="m-0 mono strong" style={{ fontSize: 15, overflowWrap: 'anywhere' }}>
              {env.marketplaceRepoUrl.replace(/^https?:\/\//, '')}
            </p>
            <p className="m-0 small text-2">
              Skills, workflows, pods, the plugin and the tsl tool. Company GitHub sign-in required.
            </p>
            {latest ? (
              <p className="m-0 small">
                Current plugin version <strong className="mono">{latest.plugin_version}</strong>{' '}
                (release <span className="mono">{latest.tag}</span>)
              </p>
            ) : null}
            <a className="tm-btn btn-primary self-start" href={env.marketplaceRepoUrl}>
              Open on GitHub
            </a>
          </div>
        </div>
      </section>

      {eng ? (
        <section className="tm-wrap pt-40 split">
          <div className="main">
            <ol className="plain-list stack gap-14">
              {steps.map((s, i) => (
                <li
                  key={s.title}
                  className="tm-card row align-start gap-16"
                  style={{ flexWrap: 'nowrap' }}
                >
                  <span className="num sm" aria-hidden="true">
                    {i + 1}
                  </span>
                  <div className="stack gap-8" style={{ flex: 1, minWidth: 0 }}>
                    <h2 className="m-0" style={{ fontSize: 17 }}>
                      <span className="sr-only">Step {i + 1}: </span>
                      {s.title}
                    </h2>
                    <p className="body text-2 m-0">{s.desc}</p>
                    {s.commands.map((c) => (
                      <CodeChip key={c} code={c} />
                    ))}
                  </div>
                </li>
              ))}
            </ol>
            <details className="tm-card">
              <summary className="strong" style={{ cursor: 'pointer', minHeight: 24 }}>
                Development seats only: add the marketplace by hand
              </summary>
              <p className="body text-2">
                Company seats get the plugin from managed settings. Only plugin developers on a
                development seat add the marketplace and install the plugin themselves (DEV-01).
              </p>
              <div className="stack gap-8">
                {developmentSeatCommands(env.marketplaceRepoSlug).map((c) => (
                  <CodeChip key={c} code={c} />
                ))}
              </div>
            </details>
          </div>
          <aside className="side" aria-label="Before you start and help">
            <div className="tm-card stack gap-8">
              <h2 className="m-0" style={{ fontSize: 17 }}>
                Before you start
              </h2>
              <ul className="list">
                {BEFORE_YOU_START.map((b) => (
                  <li key={b}>{b}</li>
                ))}
              </ul>
            </div>
            <HelpCard />
          </aside>
        </section>
      ) : (
        <section className="tm-wrap pt-40 stack gap-20">
          <div className="grid g-260" style={{ gap: 20 }}>
            {BUSINESS_STEPS.map((s, i) => (
              <div key={s.title} className="tm-card stack gap-10">
                <Badge tone="teal" className="self-start">
                  Step {i + 1}
                </Badge>
                <h2 className="m-0" style={{ fontSize: 18 }}>
                  {s.title}
                </h2>
                <p className="body text-2 m-0">{s.text}</p>
                {s.link ? (
                  <Link className="tm-link self-start" to={s.link.to}>
                    {s.link.label}
                  </Link>
                ) : null}
              </div>
            ))}
          </div>
          <HelpCard />
        </section>
      )}
    </div>
  );
}

function HelpCard() {
  return (
    <div className="tm-card stack gap-8" id="help">
      <h2 className="m-0" style={{ fontSize: 17 }}>
        Need help?
      </h2>
      <p className="body text-2 m-0">
        Ask in the AI practice channel, or read the troubleshooting guide in the repository README.
      </p>
    </div>
  );
}

/** Get started, Business view (design BizGetStarted.html). Same content and repository card. */
function BusinessGetStarted({ latest }: { latest: Release | null }) {
  const icons = ['skills', 'pods', 'person', 'workflows'] as const;
  return (
    <div className="marketing">
      <MkHero
        docTitle="Get started"
        kicker="Get started"
        title="Take AI-augmented delivery to your next client"
        lead="Four steps from first meeting to a running pod. Everything you show is client-safe."
        actions={
          <>
            <Link className="tm-btn btn-accent mk-btn-lg" to="/insights">
              Open capability map <ArrowRightIcon />
            </Link>
            <Link className="tm-btn btn-on-dark mk-btn-lg" to="/pods">
              Browse pods
            </Link>
          </>
        }
        media={
          <MkPhoto
            src={handshake}
            float={
              <span className="row gap-12" style={{ flexWrap: 'nowrap' }}>
                <span className="mk-float-icon green">
                  <CheckIcon size={18} />
                </span>
                <span className="stack gap-4">
                  <span className="small strong">Written consent first</span>
                  <span className="xsmall text-2">No client code is used before it.</span>
                </span>
              </span>
            }
          />
        }
      />

      <section className="mk-section" aria-labelledby="gs-steps">
        <div className="tm-wrap">
          <h2 className="mk-h2 m-0" id="gs-steps">
            Four steps to a running pod
          </h2>
          <ol className="plain-list mk-grid-auto narrow mk-section-body">
            {BUSINESS_STEPS.map((s, i) => (
              <Reveal as="li" key={s.title} delay={i} className="mk-tile mk-lift">
                <span className="mk-ghost-n" aria-hidden="true">
                  {i + 1}
                </span>
                <span className={`mk-square mk-sq-${i % 4}`} aria-hidden="true">
                  <BlockIcon kind={icons[i] ?? 'pods'} />
                </span>
                <h3 className="mk-tile-h sm">
                  <span className="sr-only">Step {i + 1}: </span>
                  {s.title}
                </h3>
                <p className="mk-tile-text grow">{s.text}</p>
                {s.link ? (
                  <Link className="tm-link self-start" to={s.link.to}>
                    {s.link.label}
                  </Link>
                ) : null}
              </Reveal>
            ))}
          </ol>
        </div>
      </section>

      <section className="mk-section mk-tint" aria-labelledby="gs-repo">
        <div className="tm-wrap mk-split">
          <Reveal className="mk-repo">
            <p className="kicker m-0">Skill Library repository</p>
            <h2 className="mk-h2 m-0" id="gs-repo">
              Everything lives in one repository
            </h2>
            <a className="mk-repo-link tm-link" href={env.marketplaceRepoUrl}>
              {env.marketplaceRepoUrl.replace(/^https?:\/\//, '')}
            </a>
            <p className="mk-sub m-0">
              Skills, workflows, pods, the plugin and the tsl tool. Company GitHub sign-in required.
              {latest ? (
                <>
                  {' '}
                  Current plugin version <strong className="mono">
                    {latest.plugin_version}
                  </strong>{' '}
                  (release <span className="mono">{latest.tag}</span>).
                </>
              ) : null}
            </p>
            <a className="tm-btn btn-primary self-start" href={env.marketplaceRepoUrl}>
              Open on GitHub
            </a>
          </Reveal>
          <Reveal className="stack gap-16" delay={1}>
            <MkPhoto src={team} height={320} />
            <p className="body text-2 m-0" id="help">
              <strong className="strong">Need help?</strong> Ask in the AI practice channel, or read
              the troubleshooting guide in the repository README.
            </p>
          </Reveal>
        </div>
      </section>
    </div>
  );
}
