import { describe, expect, it } from 'vitest';
import { hasCode } from './admin';

describe('hasCode: client names and aliases stay free of codes', () => {
  it.each([
    ['CL-ACME', undefined],
    ['cl_acme', undefined],
    ['Owned by PRJ-07', undefined],
    ['CL-DEMO Retail', undefined],
    ['sys-ord', undefined],
    ['cl acme', 'CL-ACME'],
    ['  CL   ACME ', 'CL-ACME'],
  ])('refuses %j', (text, own) => {
    expect(hasCode(text, own)).toBe(true);
  });

  it.each([
    ['Sys Admin Ltd', 'CL-ACME'],
    ['Acme Retail', 'CL-ACME'],
    ['Clacme', 'CL-ACME'],
    ['Demo Retail Group', 'CL-DEMO'],
  ])('allows %j', (text, own) => {
    expect(hasCode(text, own)).toBe(false);
  });
});
