import { Link, useSearchParams } from 'react-router-dom';
import { useBusiness, useCapabilityMap } from '../api/queries';
import { CapabilityMapTable } from '../components/CapabilityMapTable';
import { BarChart, HBars } from '../components/Charts';
import { ArrowRightIcon } from '../components/Icons';
import { MkHead, MkHero } from '../components/Marketing';
import { CountUp, Reveal } from '../components/Motion';
import { EmptyState, Section, Skeleton, SkeletonGrid } from '../components/States';
import { count, monthLabel, percent } from '../lib/format';

const PERIODS = [
  { id: '90d', label: 'Last 90 days' },
  { id: '12m', label: 'Last 12 months' },
  { id: 'all', label: 'All time' },
] as const;

function changeText(change: number | null): { text: string; up: boolean } {
  if (change === null) return { text: 'no previous period to compare', up: false };
  if (change > 0) return { text: `+${change} vs previous period`, up: true };
  if (change < 0) return { text: `${change} vs previous period`, up: false };
  return { text: 'same as previous period', up: false };
}

/** Insights: Business impact (board InsightsBusiness; SDD-09 §4.12). Class A data only. */
export default function InsightsBusiness() {
  const [params, setParams] = useSearchParams();
  const raw = params.get('period');
  const period = PERIODS.some((p) => p.id === raw) ? (raw as string) : '90d';
  const business = useBusiness(period);
  const map = useCapabilityMap('internal');

  const periodPicker = (
    <label className="field mk-field-dark">
      Period
      <select
        value={period}
        onChange={(e) => {
          const next = new URLSearchParams(params);
          next.set('period', e.target.value);
          setParams(next, { replace: true });
        }}
      >
        {PERIODS.map((p) => (
          <option key={p.id} value={p.id}>
            {p.label}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <div className="marketing">
      <MkHero
        docTitle="Insights"
        kicker="Impact"
        title="Results you can share with clients"
        lead="Aggregates only. No client names, tickets or repositories."
        media={
          <div className="row gap-12 mk-hero-controls">
            {periodPicker}
            <Link className="tm-btn btn-accent mk-btn-lg" to="/insights/capability-map/share">
              Share capability map <ArrowRightIcon />
            </Link>
          </div>
        }
        below={
          <Section query={business} skeleton={<SkeletonGrid count={5} />}>
            {(b) => {
              const d = b.data;
              const ch = changeText(d.prs_delivered.change);
              const tiles: { n: string | null; l: string }[] = [
                { n: count(d.prs_delivered.value), l: `pull requests delivered · ${ch.text}` },
                {
                  n: percent(d.first_try_pass.value),
                  l: 'first-try pass rate, all steps, all skills',
                },
                {
                  n: count(d.systems_served.value),
                  l: `client ${d.systems_served.value === 1 ? 'system' : 'systems'} served, across ${d.systems_served.domains} ${d.systems_served.domains === 1 ? 'domain' : 'domains'}`,
                },
                { n: count(d.engineers_using.value), l: 'engineers using the library' },
                { n: count(d.active_pods.value), l: 'active pods on live engagements' },
              ];
              return (
                <ul className="plain-list mk-impact-stats" aria-label="Impact">
                  {tiles.map((t, i) => (
                    <Reveal as="li" key={t.l} delay={i} className={`mk-bigstat c${i}`}>
                      <p className="mk-bigstat-n">
                        {t.n === null ? 'No data yet' : <CountUp value={t.n} whenVisible />}
                      </p>
                      <p className="mk-bigstat-l">{t.l}</p>
                    </Reveal>
                  ))}
                </ul>
              );
            }}
          </Section>
        }
      />

      <section className="mk-section" aria-label="Delivery">
        <div className="tm-wrap">
          <Section query={business} skeleton={<Skeleton height={280} />}>
            {(b) => {
              const d = b.data;
              const bars = d.prs_by_month.map((m) => ({
                label: monthLabel(m.month).short,
                longLabel: monthLabel(m.month).long,
                value: m.merged,
              }));
              return (
                <div className="mk-split align-start">
                  <Reveal className="mk-tile mk-grow">
                    <div>
                      <h2 className="mk-tile-h">Pull requests delivered per month</h2>
                      <p className="mk-tile-text">Merged by people after passing every check</p>
                    </div>
                    {bars.length === 0 || bars.every((x) => x.value === 0) ? (
                      <p className="stat-value nodata m-0">No data yet</p>
                    ) : (
                      <BarChart title="Pull requests per month" data={bars} />
                    )}
                  </Reveal>
                  <Reveal className="mk-tile" delay={1}>
                    <h2 className="mk-tile-h">Most-used pods</h2>
                    {d.most_used_pods.length === 0 ? (
                      <>
                        <p className="mk-tile-text">
                          No data yet. Pods show here once they are used on engagements.
                        </p>
                        <Link className="mk-more" to="/pods">
                          Explore pods <ArrowRightIcon />
                        </Link>
                      </>
                    ) : (
                      <HBars
                        label="Most-used pods, by engagements"
                        fill="fill-accent"
                        items={d.most_used_pods.map((p) => ({
                          label: p.title,
                          value: p.engagements,
                        }))}
                      />
                    )}
                  </Reveal>
                </div>
              );
            }}
          </Section>
        </div>
      </section>

      <section className="mk-section mk-green-tint" aria-labelledby="cap-map">
        <div className="tm-wrap">
          <div className="row between align-end gap-16">
            <MkHead
              id="cap-map"
              kicker="Capability map"
              tone="green"
              title="What we deliver, by role and phase"
              sub="Production skills by role and SDLC phase. Safe to show clients."
            />
            <Link className="tm-btn btn-primary" to="/insights/capability-map/share">
              Share with a client
            </Link>
          </div>
          <div className="mk-section-body mk-map-card">
            <Section query={map} skeleton={<Skeleton height={360} />}>
              {(m) =>
                m.data.rows.length === 0 ? (
                  <EmptyState title="No skills on the map yet">
                    Skills appear after the next catalogue release.
                  </EmptyState>
                ) : (
                  <CapabilityMapTable map={m.data} />
                )
              }
            </Section>
          </div>
          <p className="xsmall text-2" style={{ margin: '12px 0 0' }}>
            Pilot skills are shown to internal viewers only; the shared map hides them. A check mark
            means the skill has evidence from at least 5 real steps.
          </p>
        </div>
      </section>
    </div>
  );
}
