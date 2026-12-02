import { useState } from 'react';
import { CopyIcon } from './Icons';

/** Code block (redesign spec §4): mono command, selectable, with the existing copy button. */
export function CodeChip({
  code,
  onDark = false,
  copy = true,
}: {
  code: string;
  onDark?: boolean;
  copy?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  async function doCopy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }
  return (
    <span className={`code-block ${onDark ? 'on-dark-code' : ''}`.trim()}>
      <code className="tm-code">{code}</code>
      {copy ? (
        <button
          type="button"
          className="tm-btn copy-btn"
          onClick={() => void doCopy()}
          aria-label={`Copy command: ${code}`}
        >
          <CopyIcon />
          <span aria-live="polite" className={copied ? '' : 'sr-only'}>
            {copied ? 'Copied' : ''}
          </span>
        </button>
      ) : null}
    </span>
  );
}
