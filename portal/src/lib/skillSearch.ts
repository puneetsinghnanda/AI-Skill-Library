/**
 * Search for the Skill performance tab (Insights > Engineering): match rows on skill id and
 * version. The endpoint returns every skill version of the view in one response, so the
 * filtering happens here, not on the server.
 *
 * Every word must match (case-insensitive). Words split on spaces and `@`, so "design 1.4",
 * "design@1.4" and the workflow form "design@^1.4" all work.
 * - A word that starts with a digit is a version: it matches from the start of the version, so
 *   "1.4" finds 1.4.x, "1" finds every 1.x, and "2.0" does not find 1.2.0. A leading `v` and
 *   range characters (`^`, `~`, `=`, `<`, `>`) are dropped first.
 * - Any other word matches anywhere in the skill id or the version ("review", "beta").
 */
export interface SkillVersion {
  skill_id: string;
  version: string;
}

export function searchWords(query: string): string[] {
  return query
    .toLowerCase()
    .split(/[\s@]+/)
    .map((w) => w.replace(/^[v^~=<>]+(?=\d)/, '').replace(/^[\^~=<>]+/, ''))
    .filter(Boolean);
}

export function matchesSkillSearch(row: SkillVersion, query: string): boolean {
  const words = searchWords(query);
  if (words.length === 0) return true;
  const skill = row.skill_id.toLowerCase();
  const version = row.version.toLowerCase();
  return words.every((w) =>
    /^\d/.test(w) ? version.startsWith(w) : skill.includes(w) || version.includes(w),
  );
}
