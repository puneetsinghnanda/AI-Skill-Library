import type { ReactNode } from 'react';
import type { StatusLabel } from '../api/types';
import { runStatus, type StatusWord, type Tone } from '../lib/status';
import { LiveDot } from './Motion';
import { ToneIcon } from './Icons';

const CLASS: Record<Tone, string> = {
  pass: 'b-pass',
  find: 'b-find',
  retry: 'b-retry',
  input: 'b-input',
  esc: 'b-esc',
  abort: 'b-abort',
  cancel: 'b-cancel',
  navy: 'b-navy',
  teal: 'b-teal',
};

/** A plain badge (role, phase, version...). */
export function Badge({
  tone = 'navy',
  mono = false,
  className = '',
  children,
}: {
  tone?: Tone;
  mono?: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span className={`tm-badge ${CLASS[tone]} ${mono ? 'mono' : ''} ${className}`.trim()}>
      {children}
    </span>
  );
}

/** A status: icon plus word, never colour alone (Doc 4 §6.1, TC-POR-007). */
export function StatusBadge({
  status,
  suffix,
  className = '',
}: {
  status: StatusWord;
  suffix?: string;
  className?: string;
}) {
  return (
    <span className={`tm-badge ${CLASS[status.tone]} ${className}`.trim()} data-tone={status.tone}>
      <ToneIcon tone={status.tone} />
      {status.word}
      {suffix ? ` · ${suffix}` : null}
    </span>
  );
}

/**
 * A run's status pill. "Running" is cyan with the pulsing live dot (redesign spec §4, §5.1); every
 * other status is the ordinary status badge. The word is always present.
 */
export function RunStatusPill({
  label,
  className = '',
}: {
  label: StatusLabel;
  className?: string;
}) {
  if (label === 'Running') {
    return (
      <span className={`tm-badge b-teal ${className}`.trim()} data-tone="teal">
        <LiveDot />
        {label}
      </span>
    );
  }
  return <StatusBadge status={runStatus(label)} className={className} />;
}
