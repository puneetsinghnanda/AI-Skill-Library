/**
 * Motion utilities (redesign spec §5): scroll-in reveal, count-up, live dot and indeterminate bar.
 *
 * Every animation is off under `prefers-reduced-motion: reduce` (CSS and `reducedMotion()` here),
 * and where the browser has no matchMedia or IntersectionObserver (tests, old browsers) the final
 * state renders at once. Nothing here changes data: a count-up always ends on, and exposes to
 * assistive technology, the exact value it was given.
 */
import {
  createElement,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
  type RefObject,
} from 'react';

/** True when the viewer asked for reduced motion, or the browser cannot tell (no animation). */
export function reducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return true;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * True once the element has scrolled into view (IntersectionObserver, unobserved after the first
 * hit). Without IntersectionObserver, or when disabled, it is true at once.
 */
export function useInView(
  ref: RefObject<Element>,
  { threshold = 0.15, enabled = true }: { threshold?: number; enabled?: boolean } = {},
): boolean {
  const supported = typeof window !== 'undefined' && 'IntersectionObserver' in window;
  const [seen, setSeen] = useState(!enabled || !supported);
  useEffect(() => {
    if (seen || !enabled || !supported) return;
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setSeen(true);
          io.disconnect();
        }
      },
      { threshold },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [ref, seen, enabled, supported, threshold]);
  return seen;
}

/**
 * Fades and rises its content (18px, 0.7s) the first time it scrolls into view (threshold 0.15).
 * `delay` staggers siblings by 0.1s steps. The animation is paused until the "in view" class.
 */
export function Reveal({
  as = 'div',
  delay = 0,
  className = '',
  children,
  ...rest
}: {
  as?: 'div' | 'section' | 'li' | 'article' | 'span' | 'p';
  delay?: number;
  className?: string;
  children: ReactNode;
  id?: string;
  'aria-labelledby'?: string;
}) {
  const ref = useRef<HTMLElement>(null);
  const seen = useInView(ref);
  return createElement(
    as,
    {
      ref,
      className: `reveal ${seen ? 'is-in' : ''} ${className}`.trim(),
      style: delay ? ({ '--reveal-delay': `${delay * 0.1}s` } as CSSProperties) : undefined,
      ...rest,
    },
    children,
  );
}

const COUNT = /^(\d{1,3}(?:,\d{3})+|\d+)(%?)$/;

/** Parses "1,234" or "53%"; null when the value is not a plain integer (it then shows as is). */
export function parseCount(value: string): { n: number; commas: boolean; suffix: string } | null {
  const m = COUNT.exec(value.trim());
  if (!m || m[1] === undefined) return null;
  return { n: Number(m[1].replace(/,/g, '')), commas: m[1].includes(','), suffix: m[2] ?? '' };
}

const easeOutCubic = (k: number) => 1 - (1 - k) ** 3;

/**
 * Counts a headline number up from 0 once, over 1.2s (ease-out cubic), when it first renders, or
 * when it is 50% visible with `whenVisible`. It never replays: a re-render or a polling refresh
 * with a new value shows the new value directly. Screen readers get the final value only.
 */
export function CountUp({ value, whenVisible = false }: { value: string; whenVisible?: boolean }) {
  const ref = useRef<HTMLSpanElement>(null);
  const played = useRef(false);
  const [shown, setShown] = useState<string | null>(null);
  const parsed = parseCount(value);
  // Decided on the first render only, so a later refresh (0 -> 3) never starts a count-up.
  const eligible = useRef<boolean | null>(null);
  if (eligible.current === null)
    eligible.current = parsed !== null && parsed.n > 0 && !reducedMotion();
  const animate = eligible.current;
  const visible = useInView(ref, { threshold: 0.5, enabled: whenVisible && animate });
  const target = useRef(parsed);
  target.current = parsed;

  useLayoutEffect(() => {
    if (played.current || !animate || !visible) return;
    const p = target.current;
    if (!p) return;
    played.current = true;
    const fmt = (n: number) => `${p.commas ? n.toLocaleString('en-US') : String(n)}${p.suffix}`;
    setShown(fmt(0));
    const t0 = performance.now();
    let raf = 0;
    let done = false;
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 1200);
      if (k >= 1) {
        done = true;
        setShown(null);
        return;
      }
      setShown(fmt(Math.round(p.n * easeOutCubic(k))));
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => {
      cancelAnimationFrame(raf);
      // Interrupted before the end (StrictMode re-run): allow the one real run to happen.
      if (!done) played.current = false;
      setShown(null);
    };
  }, [animate, visible]);

  return (
    <span ref={ref} className="countup">
      {shown === null ? (
        value
      ) : (
        <>
          <span aria-hidden="true">{shown}</span>
          <span className="sr-only">{value}</span>
        </>
      )}
    </span>
  );
}

/** Solid dot with a pinging ring. Only for things that are running now (spec §5.1). */
export function LiveDot({ className = '' }: { className?: string }) {
  return (
    <span className={`live-dot ${className}`.trim()} aria-hidden="true">
      <span />
    </span>
  );
}

/** 35%-wide cyan segment sliding along a track; only while a run is running (spec §5.1). */
export function IndeterminateBar({ className = '' }: { className?: string }) {
  return <div className={`indet-bar ${className}`.trim()} aria-hidden="true" />;
}
