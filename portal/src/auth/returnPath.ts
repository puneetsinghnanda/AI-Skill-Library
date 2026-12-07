/**
 * The one check for a path the portal returns to after sign-in (no open redirect, SEC-01).
 *
 * Browsers read `\` as `/` and drop tab, CR and LF from URLs, so `/\evil.example` and
 * `/<TAB>/evil.example` both become `//evil.example`: another site. A path is safe only if it
 * starts with a single `/`, holds no backslash and no ASCII control character, and still
 * resolves to the same origin. `/auth/` paths are refused so sign-in never loops.
 */
const PROBE = 'https://portal.invalid';
// eslint-disable-next-line no-control-regex
const UNSAFE_CHARS = /[\\\u0000-\u001f\u007f]/;

export function isSafeReturnPath(path: string | null | undefined): path is string {
  if (!path || !path.startsWith('/') || path.startsWith('//') || path.startsWith('/auth/'))
    return false;
  if (UNSAFE_CHARS.test(path)) return false;
  try {
    return new URL(path, PROBE).origin === PROBE;
  } catch {
    return false;
  }
}
