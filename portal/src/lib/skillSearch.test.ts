import { describe, expect, it } from 'vitest';
import { matchesSkillSearch, searchWords } from './skillSearch';

const ROWS = [
  { skill_id: 'requirement-review', version: '1.2.0' },
  { skill_id: 'design', version: '1.4.0' },
  { skill_id: 'threat-model', version: '1.0.0' },
  { skill_id: 'test-automation', version: '0.9.0' },
];
const hits = (q: string) =>
  ROWS.filter((r) => matchesSkillSearch(r, q)).map((r) => `${r.skill_id}@${r.version}`);

describe('matchesSkillSearch', () => {
  it('an empty or blank query keeps every row', () => {
    expect(hits('')).toHaveLength(4);
    expect(hits('   ')).toHaveLength(4);
  });

  it('matches on the skill id, case-insensitive and by part of the name', () => {
    expect(hits('design')).toEqual(['design@1.4.0']);
    expect(hits('THREAT')).toEqual(['threat-model@1.0.0']);
    expect(hits('review')).toEqual(['requirement-review@1.2.0']);
  });

  it('matches on the version from its start', () => {
    expect(hits('1.0')).toEqual(['threat-model@1.0.0']);
    expect(hits('0.9.0')).toEqual(['test-automation@0.9.0']);
    expect(hits('v1.4')).toEqual(['design@1.4.0']);
    expect(hits('1')).toEqual(['requirement-review@1.2.0', 'design@1.4.0', 'threat-model@1.0.0']);
    // not inside it: 2.0 is not 1.2.0
    expect(hits('2.0')).toEqual([]);
    expect(hits('4.0')).toEqual([]);
  });

  it('a word that is not a version also matches a pre-release tag', () => {
    const beta = { skill_id: 'design', version: '2.0.0-beta.1' };
    expect(matchesSkillSearch(beta, 'beta')).toBe(true);
    expect(matchesSkillSearch(beta, 'design 2')).toBe(true);
  });

  it('every word must match the skill or the version', () => {
    expect(hits('review 1.2')).toEqual(['requirement-review@1.2.0']);
    expect(hits('design 1.2')).toEqual([]);
    expect(hits('design@1.4')).toEqual(['design@1.4.0']);
    expect(hits('design@^1.4')).toEqual(['design@1.4.0']);
    expect(hits('test ~0.9')).toEqual(['test-automation@0.9.0']);
  });

  it('a word that matches nothing gives no rows', () => {
    expect(hits('deploy')).toEqual([]);
    expect(hits('2.0')).toEqual([]);
  });
});

describe('searchWords', () => {
  it('splits on spaces and @ and drops range characters', () => {
    expect(searchWords('  Design@^1.4  v2 ')).toEqual(['design', '1.4', '2']);
    expect(searchWords('>=1.0 <2')).toEqual(['1.0', '2']);
  });

  it('keeps a skill id that starts with v', () => {
    expect(searchWords('verify')).toEqual(['verify']);
  });
});
