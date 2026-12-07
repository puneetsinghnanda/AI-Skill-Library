/** Return path after sign-in: same-origin portal paths only (SEC-01, no open redirect). */
import { describe, expect, it } from 'vitest';
import { returnPath } from './github';
import { safeReturnPath } from './msal';
import { isSafeReturnPath } from './returnPath';

const B = '\\';
const UNSAFE = [
  '',
  'skills',
  'https://evil.example/',
  '//evil.example',
  `/${B}evil.example`,
  `/${B}${B}evil.example`,
  `/skills/${B}x`,
  '/\t/evil.example',
  '/\n/evil.example',
  '/\r/evil.example',
  '/\u0000/evil.example',
  '/\u007f/evil.example',
  '/auth/callback',
  '/auth/github/login?return_to=/x',
];
const SAFE = [
  '/',
  '/skills',
  '/skills?q=a%26b',
  '/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD#log',
  '/%5Cx',
];

describe('isSafeReturnPath', () => {
  it.each(UNSAFE)('refuses %j', (p) => {
    expect(isSafeReturnPath(p)).toBe(false);
  });

  it.each(SAFE)('accepts %j', (p) => {
    expect(isSafeReturnPath(p)).toBe(true);
  });

  it('refuses null and undefined', () => {
    expect(isSafeReturnPath(null)).toBe(false);
    expect(isSafeReturnPath(undefined)).toBe(false);
  });

  it('every accepted path stays on the portal origin', () => {
    for (const p of SAFE)
      expect(new URL(p, 'https://portal.example').origin).toBe('https://portal.example');
  });
});

describe('both sign-in providers use the same check', () => {
  it.each(UNSAFE)('GitHub returnPath and MSAL safeReturnPath refuse %j', (p) => {
    expect(returnPath(p)).toBe('/');
    expect(safeReturnPath(p)).toBeNull();
  });

  it.each(SAFE)('GitHub returnPath and MSAL safeReturnPath keep %j', (p) => {
    expect(returnPath(p)).toBe(p);
    expect(safeReturnPath(p)).toBe(p);
  });
});
