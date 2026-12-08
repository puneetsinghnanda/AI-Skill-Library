import type { ReactNode } from 'react';
import { CountUp } from './Motion';

export type TileTone = 'pass' | 'input' | 'esc' | 'abort' | 'live' | undefined;

/**
 * Stat tile: label, value, sub-line. A null value shows "No data yet" (SDD-08 §10.4; Doc 4 §2.0.5,
 * C-09) or "Not enough data" for low volume. Value colour only for status meaning.
 * `countUp` counts a plain integer or percentage up once when it first renders (spec §5.1), or
 * when it is 50% visible with `'visible'` (spec §5.2). The DOM always ends on the exact value.
 */
export function StatTile({
  label,
  value,
  sub,
  tone,
  size = 'md',
  reason,
  countUp = false,
}: {
  label: string;
  value: string | null | undefined;
  sub?: ReactNode;
  tone?: TileTone;
  size?: 'md' | 'lg' | 'xl';
  reason?: 'no_data' | 'low_volume';
  countUp?: boolean | 'visible';
}) {
  const empty = value === null || value === undefined;
  const sizeClass = size === 'xl' ? 'lg' : size === 'lg' ? '' : 'md';
  return (
    <div className="tm-card stat">
      <p className="stat-label">{label}</p>
      {empty ? (
        <p className="stat-value nodata">
          {reason === 'low_volume' ? 'Not enough data' : 'No data yet'}
        </p>
      ) : (
        <p className={`stat-value ${sizeClass} ${tone ? `tone-${tone}` : ''}`.trim()}>
          {countUp ? <CountUp value={value} whenVisible={countUp === 'visible'} /> : value}
        </p>
      )}
      {sub ? <p className="stat-sub">{sub}</p> : null}
    </div>
  );
}
