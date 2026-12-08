/** Motion utilities (redesign spec §5): count-up runs once, reduced motion shows final values. */
import { act, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CountUp, parseCount, reducedMotion } from './Motion';

function mockMotion(reduce: boolean) {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: query.includes('reduce') ? reduce : false,
    media: query,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  })) as unknown as typeof window.matchMedia;
}

afterEach(() => {
  vi.useRealTimers();
  // jsdom has no matchMedia; put it back the way the other tests see it.
  delete (window as Partial<Window>).matchMedia;
});

describe('parseCount', () => {
  it('reads integers, thousands and percentages, and nothing else', () => {
    expect(parseCount('53%')).toEqual({ n: 53, commas: false, suffix: '%' });
    expect(parseCount('1,234')).toEqual({ n: 1234, commas: true, suffix: '' });
    expect(parseCount('3.6 min')).toBeNull();
    expect(parseCount('No data yet')).toBeNull();
  });
});

describe('CountUp', () => {
  it('counts from 0 to the exact value once, exposing only the final value to screen readers', () => {
    mockMotion(false);
    vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] });
    const { container, rerender } = render(<CountUp value="53%" />);
    // During the animation the visual copy is hidden from assistive tech; the real value is there.
    expect(container.querySelector('[aria-hidden="true"]')?.textContent).toBe('0%');
    expect(container.querySelector('.sr-only')?.textContent).toBe('53%');
    act(() => {
      vi.advanceTimersByTime(600);
    });
    const mid = Number(
      container.querySelector('[aria-hidden="true"]')?.textContent?.replace('%', ''),
    );
    expect(mid).toBeGreaterThan(0);
    expect(mid).toBeLessThan(53);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(container.textContent).toBe('53%');
    expect(container.querySelector('[aria-hidden="true"]')).toBeNull();

    // A polling refresh with a new value shows it directly: no replay.
    rerender(<CountUp value="60%" />);
    expect(container.textContent).toBe('60%');
    expect(container.querySelector('[aria-hidden="true"]')).toBeNull();
    act(() => {
      vi.advanceTimersByTime(200);
    });
    expect(container.textContent).toBe('60%');
  });

  it('does not start on a later refresh when the first value was 0', () => {
    mockMotion(false);
    vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] });
    const { container, rerender } = render(<CountUp value="0" />);
    expect(container.textContent).toBe('0');
    rerender(<CountUp value="4" />);
    expect(container.textContent).toBe('4');
    expect(container.querySelector('[aria-hidden="true"]')).toBeNull();
  });

  it('shows the final value at once under prefers-reduced-motion', () => {
    mockMotion(true);
    expect(reducedMotion()).toBe(true);
    render(<CountUp value="1,234" />);
    expect(screen.getByText('1,234')).toBeInTheDocument();
    expect(document.querySelector('[aria-hidden="true"]')).toBeNull();
  });

  it('treats a browser without matchMedia as reduced motion (final value, no animation)', () => {
    expect(reducedMotion()).toBe(true);
    render(<CountUp value="12" />);
    expect(screen.getByText('12')).toBeInTheDocument();
  });
});
