import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { PageTitle } from './Heading';

/** Chevron-left back link, 14px/600 (spec §4). Kept as a plain router link. */
export function BackLink({
  to,
  children,
  className = '',
}: {
  to: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Link className={`back-link ${className}`.trim()} to={to}>
      <svg
        width={16}
        height={16}
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
        focusable="false"
      >
        <path d="M15 18l-6-6 6-6" />
      </svg>
      {children}
    </Link>
  );
}

/**
 * The dark title band (redesign spec §3.3): full-bleed `--tm-dark` with a blue glow top-left and a
 * cyan glow top-right. Holds the page's back link, its one h1, the sub-text and the actions. Used
 * by every Engineer screen and by the admin screens in both views.
 */
export function TitleBand({
  title,
  docTitle,
  back,
  eyebrow,
  sub,
  actions,
  after,
  titleClassName = 'page-h1',
  children,
}: {
  /** The h1 content. */
  title: ReactNode;
  /** document.title (PageTitle). */
  docTitle: string;
  back?: ReactNode;
  eyebrow?: ReactNode;
  sub?: ReactNode;
  actions?: ReactNode;
  /** Extra lines under the title block, inside the band (badges, notes). */
  after?: ReactNode;
  titleClassName?: string;
  /** Content placed right after the h1 on the same line (status pill). */
  children?: ReactNode;
}) {
  return (
    <div className="title-band on-dark">
      <div className="tm-wrap title-band-inner">
        {back ? <div className="title-band-back no-print">{back}</div> : null}
        <div className="title-band-row">
          <div className="title-band-text">
            {eyebrow ? <p className="kicker">{eyebrow}</p> : null}
            <div className="title-band-h1">
              <PageTitle title={docTitle} className={titleClassName}>
                {title}
              </PageTitle>
              {children}
            </div>
            {sub ? <div className="title-band-sub">{sub}</div> : null}
            {after}
          </div>
          {actions ? <div className="title-band-actions">{actions}</div> : null}
        </div>
      </div>
    </div>
  );
}
