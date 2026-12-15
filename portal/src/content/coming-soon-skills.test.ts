/** Coming-soon skills (docs/product/coming-soon-skills.md): a planned skill is never a built one. */
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { COMING_SOON_SKILLS, matchesComingSoon } from './coming-soon-skills';

const skillsDir = resolve(__dirname, '../../../plugins/truminds/skills');
const ROLES = [
  'business-analyst',
  'solution-architect',
  'developer',
  'qa-engineer',
  'security',
  'devops',
  'ux-designer',
  'delivery-manager',
];
const PHASES = ['requirements', 'design', 'build', 'test', 'operate'];

describe('coming-soon skills', () => {
  it('lists the 50 skills of the catalogue doc, each id once', () => {
    expect(COMING_SOON_SKILLS).toHaveLength(50);
    expect(new Set(COMING_SOON_SKILLS.map((s) => s.id)).size).toBe(50);
  });

  it.each(COMING_SOON_SKILLS.map((s) => [s.id, s] as const))(
    '%s has a valid id, role, phase and texts',
    (_id, s) => {
      expect(s.id).toMatch(/^[a-z][a-z0-9-]*$/);
      expect(ROLES).toContain(s.agent_role);
      expect(PHASES).toContain(s.phase);
      expect(s.title.length).toBeLessThanOrEqual(60);
      expect(s.summary.length).toBeLessThanOrEqual(160);
      expect(s.output).toMatch(/^[a-z][a-z0-9-]*\.v[0-9]+$/);
    },
  );

  it.each(COMING_SOON_SKILLS.map((s) => s.id))(
    '%s is not built yet (no folder in plugins/truminds/skills)',
    (id) => {
      expect(existsSync(resolve(skillsDir, id))).toBe(false);
    },
  );

  it('matches by role and by the whole query, as the catalogue API does', () => {
    const rb = COMING_SOON_SKILLS.find((s) => s.id === 'rollback-plan')!;
    expect(matchesComingSoon(rb, '', '')).toBe(true);
    expect(matchesComingSoon(rb, '', 'devops')).toBe(true);
    expect(matchesComingSoon(rb, '', 'security')).toBe(false);
    expect(matchesComingSoon(rb, 'ROLLBACK', '')).toBe(true);
    expect(matchesComingSoon(rb, 'rollback-plan.v1', '')).toBe(true);
    // One substring, not separate words: the API returns nothing for these either.
    expect(matchesComingSoon(rb, 'rollback data', '')).toBe(false);
    expect(matchesComingSoon(rb, 'rollback zzz', '')).toBe(false);
  });

  it('matches the role label, as the catalogue API does', () => {
    const rb = COMING_SOON_SKILLS.find((s) => s.id === 'rollback-plan')!;
    expect(matchesComingSoon(rb, 'devops', '', 'DevOps')).toBe(true);
    const ba = COMING_SOON_SKILLS.find((s) => s.agent_role === 'business-analyst')!;
    expect(matchesComingSoon(ba, 'business analyst', '', 'Business Analyst')).toBe(true);
  });
});
