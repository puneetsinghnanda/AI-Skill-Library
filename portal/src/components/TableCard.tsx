import type { ReactNode } from 'react';

/**
 * Table card (spec §4): a white card with a 17px title and an optional right-side control, holding
 * a `TableRegion` (which keeps its own focusable, labelled scroll region) and optional footer.
 */
export function TableCard({
  title,
  id,
  aside,
  children,
  footer,
  className = '',
}: {
  title: ReactNode;
  id?: string;
  aside?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
}) {
  return (
    <div className={`table-card ${className}`.trim()}>
      <div className="table-card-head">
        <h2 className="table-card-title" id={id}>
          {title}
        </h2>
        {aside}
      </div>
      {children}
      {footer ? <div className="table-card-foot">{footer}</div> : null}
    </div>
  );
}
