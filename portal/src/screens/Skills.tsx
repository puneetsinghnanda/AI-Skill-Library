import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useSkills, useSummary } from '../api/queries';
import { useView } from '../app/ViewContext';
import { FilterChips } from '../components/FilterChips';
import { SearchIcon } from '../components/Icons';
import { MkHero } from '../components/Marketing';
import { Reveal } from '../components/Motion';
import { EmptyState, Section, Skeleton, SkeletonGrid } from '../components/States';
import { TableRegion } from '../components/TableRegion';
import { TitleBand } from '../components/TitleBand';
import { StatusBadge } from '../components/StatusBadge';
import { env } from '../config/env';
import { COMING_SOON_SKILLS, matchesComingSoon } from '../content/coming-soon-skills';
import { humanize, percent } from '../lib/format';
import { COMING_SOON, skillStatus } from '../lib/status';

/** Skills (board Skills; SDD-09 §4.6). Search is debounced 250 ms and kept in the URL. */
export default function Skills() {
  const { view } = useView();
  const eng = view === 'engineer';
  const [params, setParams] = useSearchParams();
  const urlQ = params.get('q') ?? '';
  const role = params.get('role') ?? '';
  const [text, setText] = useState(urlQ);

  useEffect(() => setText(urlQ), [urlQ]);
  useEffect(() => {
    const h = window.setTimeout(() => {
      if (text.trim() === urlQ) return;
      const next = new URLSearchParams(params);
      if (text.trim()) next.set('q', text.trim());
      else next.delete('q');
      setParams(next, { replace: true });
    }, 250);
    return () => window.clearTimeout(h);
  }, [text, urlQ, params, setParams]);

  const summary = useSummary();
  const skills = useSkills({
    q: urlQ || undefined,
    role: role || undefined,
    // Business view asks for the client-facing statuses only; engineers get the server default,
    // which adds drafts for engineer-family roles (SDD-01 §7).
    status: eng ? undefined : 'pilot,production',
    period: '90d',
    limit: 100,
  });
  const roleOptions = [
    { id: '', label: 'All roles' },
    ...(summary.data?.data.roles ?? []).map((r) => ({ id: r.id, label: r.label })),
  ];

  function pickRole(id: string) {
    const next = new URLSearchParams(params);
    if (id) next.set('role', id);
    else next.delete('role');
    setParams(next, { replace: true });
  }

  const items = skills.data?.data.items ?? [];
  const roleLabel = (id: string) =>
    summary.data?.data.roles.find((r) => r.id === id)?.label ?? humanize(id);
  // Planned skills are static content, filtered here with the same search and role as the API.
  const soon = COMING_SOON_SKILLS.filter((s) =>
    matchesComingSoon(s, urlQ, role, roleLabel(s.agent_role)),
  );
  const soonCount = `${soon.length} ${soon.length === 1 ? 'skill' : 'skills'} coming soon`;

  if (!eng) {
    // Business view (design BizSkills.html). The headline carries no count.
    const roles = summary.data?.data.roles ?? [];
    const roleTone = (id: string) =>
      Math.max(
        0,
        roles.findIndex((r) => r.id === id),
      ) % 5;
    const fan = items.slice(0, 3);
    return (
      <div className="marketing">
        <MkHero
          docTitle="Skills"
          kicker="Skill catalogue"
          title="AI skills, one for every step of delivery"
          lead="Small, technology-independent skills by role and SDLC phase. Production skills can be offered to clients today."
          after={
            <form
              role="search"
              aria-label="Search the skill catalogue"
              onSubmit={(e) => e.preventDefault()}
              className="mk-hero-search"
            >
              <label className="mk-search">
                <SearchIcon size={20} />
                <span className="sr-only">Search skills</span>
                <input
                  type="search"
                  value={text}
                  maxLength={60}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="Search by task, e.g. threat, test, estimate"
                />
              </label>
            </form>
          }
          media={
            fan.length ? (
              <div className="mk-fan" aria-hidden="true">
                {fan.map((s) => (
                  <div key={s.id}>
                    <span className="r" data-t={s.agent_role_label} />
                    <span className="t" data-t={s.title} />
                    <span className="d" data-t={s.summary} />
                  </div>
                ))}
              </div>
            ) : undefined
          }
        />
        <section className="mk-section" aria-label="Skill catalogue" style={{ paddingTop: 56 }}>
          <div className="tm-wrap stack gap-24">
            <div role="group" aria-label="Filter by role" className="mk-pills">
              {roleOptions.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  aria-pressed={role === o.id}
                  onClick={() => pickRole(o.id)}
                >
                  {o.label}
                </button>
              ))}
            </div>
            <p className="body text-2 m-0" aria-live="polite">
              <strong className="strong">{skills.isPending ? '…' : items.length}</strong> skills ·
              production and pilot
              {soon.length ? `, plus ${soonCount}` : null}
            </p>
            <Section query={skills} skeleton={<SkeletonGrid count={6} height={190} cls="g-290" />}>
              {() =>
                items.length + soon.length === 0 ? (
                  <EmptyState title="No skills match">
                    Try another word, or clear the role filter.
                  </EmptyState>
                ) : (
                  <ul className="plain-list mk-grid-fill">
                    {items.map((s, n) => (
                      <Reveal as="li" key={s.id} delay={n % 6}>
                        <Link to={`/skills/${s.id}`} className="mk-tile" style={{ height: '100%' }}>
                          <span className="row between gap-8">
                            <span className={`mk-role-dot t${roleTone(s.agent_role)}`}>
                              {s.agent_role_label}
                            </span>
                            <StatusBadge status={skillStatus(s.status)} />
                          </span>
                          <span className="mk-tile-h sm">{s.title}</span>
                          <span className="mk-tile-text grow">{s.summary}</span>
                          <span className="row gap-6">
                            <span className="mk-tag">{humanize(s.phase)}</span>
                            {s.outputs.length ? (
                              <span className="mk-tag mono">Output: {s.outputs.join(', ')}</span>
                            ) : null}
                          </span>
                        </Link>
                      </Reveal>
                    ))}
                    {/* Coming-soon skills come last; no detail page, so the card is not a link. */}
                    {soon.map((s, n) => (
                      <Reveal as="li" key={s.id} delay={(items.length + n) % 6}>
                        <div className="mk-tile" style={{ height: '100%' }}>
                          <span className="row between gap-8">
                            <span className={`mk-role-dot t${roleTone(s.agent_role)}`}>
                              {roleLabel(s.agent_role)}
                            </span>
                            <StatusBadge status={COMING_SOON} />
                          </span>
                          <span className="mk-tile-h sm">{s.title}</span>
                          <span className="mk-tile-text grow">{s.summary}</span>
                          <span className="row gap-6">
                            <span className="mk-tag">{humanize(s.phase)}</span>
                            <span className="mk-tag mono">Output: {s.output}</span>
                          </span>
                        </div>
                      </Reveal>
                    ))}
                  </ul>
                )
              }
            </Section>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="pb-56">
      <TitleBand
        docTitle="Skills"
        title="Skills"
        sub={'Every skill in production, pilot and draft, and the skills coming soon.'}
        actions={
          <a className="tm-btn btn-light" href={env.marketplaceRepoUrl}>
            View on GitHub
          </a>
        }
      />

      <section className="tm-wrap pt-16 stack gap-16">
        <form
          role="search"
          aria-label="Search the skill catalogue"
          onSubmit={(e) => e.preventDefault()}
        >
          <label className="search-large on-card">
            <SearchIcon size={18} />
            <span className="sr-only">Search skills</span>
            <input
              type="search"
              value={text}
              maxLength={60}
              onChange={(e) => setText(e.target.value)}
              placeholder="Search by task, role, phase or output"
            />
          </label>
        </form>
        <FilterChips
          label="Filter by role"
          options={roleOptions}
          value={role}
          onChange={pickRole}
        />
        <Section query={skills} skeleton={<Skeleton height={420} />}>
          {() =>
            items.length + soon.length === 0 ? (
              <EmptyState title="No skills match">
                Try another word, or clear the role filter.
              </EmptyState>
            ) : (
              <TableRegion label="Skills" minWidth={860}>
                <thead>
                  <tr>
                    <th scope="col">Skill</th>
                    <th scope="col">Role</th>
                    <th scope="col">Phase</th>
                    <th scope="col">Status</th>
                    <th scope="col">Version</th>
                    <th scope="col">First-try</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((x) => (
                    <tr key={x.id}>
                      <td style={{ maxWidth: 480 }}>
                        <Link className="strong skill-row-link" to={`/skills/${x.id}`}>
                          {x.title}
                        </Link>
                        <span className="block small text-2">{x.summary}</span>
                      </td>
                      <td>{x.agent_role_label}</td>
                      <td>{humanize(x.phase)}</td>
                      <td>
                        <StatusBadge status={skillStatus(x.status)} />
                      </td>
                      <td className="mono small">
                        {x.id} v{x.current_version}
                      </td>
                      <td>{x.first_try_pass === null ? '—' : percent(x.first_try_pass)}</td>
                    </tr>
                  ))}
                  {/* Coming-soon skills come last: no detail page, no version, no runs yet. */}
                  {soon.map((x) => (
                    <tr key={x.id}>
                      <td style={{ maxWidth: 480 }}>
                        <span className="strong">{x.title}</span>
                        <span className="block small text-2">{x.summary}</span>
                      </td>
                      <td>{roleLabel(x.agent_role)}</td>
                      <td>{humanize(x.phase)}</td>
                      <td>
                        <StatusBadge status={COMING_SOON} />
                      </td>
                      <td className="mono small">{x.id}</td>
                      <td>—</td>
                    </tr>
                  ))}
                </tbody>
              </TableRegion>
            )
          }
        </Section>
      </section>
    </div>
  );
}
