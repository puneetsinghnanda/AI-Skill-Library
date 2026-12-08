/**
 * Business view marketing blocks (redesign spec §6): the dark hero with an optional photo, the
 * photo frame, and the gradient-border CTA band. Layout only: every number and name inside comes
 * from the caller's existing query. Photos are the design's own (docs/redesign/design/img).
 */
import type { ReactNode } from 'react';
import { BrandMark } from './BrandMark';
import { PageTitle } from './Heading';
import { Reveal } from './Motion';

/** Rounded photo frame. Decorative unless `alt` is given. `float` is a card pinned bottom-left. */
export function MkPhoto({
  src,
  alt = '',
  height = 440,
  float,
  className = '',
}: {
  src: string;
  alt?: string;
  height?: number;
  float?: ReactNode;
  className?: string;
}) {
  return (
    <div className={`mk-photo-wrap ${className}`.trim()}>
      <div className="mk-photo" style={{ height }}>
        <img src={src} alt={alt} loading="lazy" decoding="async" />
      </div>
      {float ? (
        <div className="mk-photo-float" aria-hidden="true">
          {float}
        </div>
      ) : null}
    </div>
  );
}

/** Dark hero band with glows and a grid (Biz*.html section 1). Holds the page's one h1. */
export function MkHero({
  docTitle,
  kicker,
  title,
  lead,
  actions,
  media,
  back,
  pre,
  after,
  below,
}: {
  docTitle: string;
  kicker?: ReactNode;
  title: ReactNode;
  lead?: ReactNode;
  actions?: ReactNode;
  /** Right-hand column, usually an MkPhoto. */
  media?: ReactNode;
  back?: ReactNode;
  /** Chips shown above the kicker and title (kind, status). */
  pre?: ReactNode;
  after?: ReactNode;
  /** Full-width content under the hero row (stat tiles). */
  below?: ReactNode;
}) {
  return (
    <section className="mk-hero mk-page-hero on-dark">
      <span className="mk-glow mk-glow-a" aria-hidden="true" />
      <span className="mk-glow mk-glow-b" aria-hidden="true" />
      <span className="mk-glow mk-glow-c" aria-hidden="true" />
      <span className="mk-grid-bg" aria-hidden="true" />
      <div className="tm-wrap mk-page-hero-inner">
        {back ? <div className="title-band-back no-print">{back}</div> : null}
        <div className={`mk-page-hero-row${media ? '' : ' solo'}`}>
          <div className="mk-hero-text">
            {pre ? <div className="row gap-8">{pre}</div> : null}
            {kicker ? <p className="kicker m-0">{kicker}</p> : null}
            <PageTitle title={docTitle} className="mk-h1 mk-h1-page">
              {title}
            </PageTitle>
            {lead ? <div className="mk-lead">{lead}</div> : null}
            {actions ? <div className="row gap-12">{actions}</div> : null}
            {after}
          </div>
          {media ? <div className="mk-hero-media">{media}</div> : null}
        </div>
        {below}
      </div>
    </section>
  );
}

/** Centered section heading: kicker, h2 and sub-text. */
export function MkHead({
  id,
  kicker,
  title,
  sub,
  center = false,
  tone,
}: {
  id: string;
  kicker?: ReactNode;
  title: ReactNode;
  sub?: ReactNode;
  center?: boolean;
  /** Kicker colour, as in the design: blue, teal, coral or green. */
  tone?: 'blue' | 'teal' | 'coral' | 'green';
}) {
  return (
    <Reveal className={`mk-head${center ? ' center' : ''}`}>
      {kicker ? <p className={`kicker m-0${tone ? ` kicker-${tone}` : ''}`}>{kicker}</p> : null}
      <h2 className="mk-h2" id={id}>
        {title}
      </h2>
      {sub ? <p className="mk-sub">{sub}</p> : null}
    </Reveal>
  );
}

/** The dark CTA band with the moving gradient border (Main.html #contact). */
export function MkCtaBand({
  id,
  title,
  sub,
  actions,
}: {
  id: string;
  title: ReactNode;
  sub?: ReactNode;
  actions: ReactNode;
}) {
  return (
    <section className="mk-section" aria-labelledby={id}>
      <div className="tm-wrap">
        <Reveal className="mk-cta-dark">
          <div className="mk-cta-dark-inner on-dark">
            <span className="mk-cta-glow" aria-hidden="true" />
            <h2 className="mk-cta-h" id={id}>
              {title}
            </h2>
            {sub ? <p className="mk-cta-sub">{sub}</p> : null}
            <div className="row gap-12 center">{actions}</div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/** Round initials avatar, as on the design's pod cards. `tone` picks the brand colour. */
export function MkAvatar({ label, tone, title }: { label: string; tone: number; title?: string }) {
  return (
    <span className={`mk-avatar mk-tone-${tone % 4}`} title={title}>
      {label}
    </span>
  );
}

/** Two-letter initials from a role or agent name ("Full-stack Developer" → "FD"). */
export function initials(name: string): string {
  const words = name.split(/[s-]+/).filter(Boolean);
  const a = words[0] ?? '';
  const b = words.length > 1 ? (words[words.length - 1] ?? '') : '';
  return (b ? (a[0] ?? '') + (b[0] ?? '') : a.slice(0, 2)).toUpperCase();
}

const WORDS = [
  'Zero',
  'One',
  'Two',
  'Three',
  'Four',
  'Five',
  'Six',
  'Seven',
  'Eight',
  'Nine',
  'Ten',
  'Eleven',
  'Twelve',
];

/** A count as a word for headings ("Three AI agents"), digits above twelve. */
export function countWord(n: number, lower = false): string {
  const w = WORDS[n] ?? String(n);
  return lower ? w.toLowerCase() : w;
}

/**
 * Printable sheet (design BizPodOnePager.html, BizCapabilityMap.html): a short dark band with the
 * back link and print button, then a white page with a photo header, the brand line, a kicker,
 * the h1 and the content. Prints as a plain document (print.css hides the band and photo).
 */
export function PrintSheet({
  docTitle,
  back,
  photo,
  badge,
  kicker,
  title,
  lead,
  footer,
  children,
}: {
  docTitle: string;
  back: ReactNode;
  photo: string;
  badge?: ReactNode;
  kicker: ReactNode;
  title: ReactNode;
  lead?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="mk-sheet-page">
      <div className="mk-sheet-band on-dark no-print">
        <div className="tm-wrap row between gap-12">
          {back}
          <button type="button" className="tm-btn btn-accent" onClick={() => window.print()}>
            Print or save as PDF
          </button>
        </div>
      </div>
      <article className="mk-sheet">
        <div className="mk-sheet-photo">
          <img src={photo} alt="" />
        </div>
        <div className="mk-sheet-body">
          <div className="mk-sheet-brand">
            <span className="row gap-8">
              <BrandMark size={28} />
              <span className="mk-sheet-word">truminds</span>
              <span className="small text-2">· AI Skill Library</span>
            </span>
            {badge}
          </div>
          <p className="mk-sheet-kicker">{kicker}</p>
          <PageTitle title={docTitle} className="mk-sheet-h1">
            {title}
          </PageTitle>
          {lead ? <p className="mk-sheet-lead">{lead}</p> : null}
          {children}
          {footer ? <p className="mk-sheet-foot">{footer}</p> : null}
        </div>
      </article>
    </div>
  );
}
