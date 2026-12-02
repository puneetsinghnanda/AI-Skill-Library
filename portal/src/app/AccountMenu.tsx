import { useEffect, useId, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ROLE_LABELS, type GrantRole } from '../api/admin';
import type { MeData } from '../api/types';
import { useAuth } from '../auth/port';
import { initials } from '../lib/format';

function SignOutIcon() {
  return (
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
      <path d="M15 4h4v16h-4" />
      <path d="M10 8l-4 4 4 4" />
      <path d="M6 12h10" />
    </svg>
  );
}

/** Role names from the session, as `/v1/me` sends them, in plain words; unique, in order. */
export function sessionRoles(me: MeData): string[] {
  const words = me.roles.map((r) => ROLE_LABELS[r.role as GrantRole] ?? r.role);
  return [...new Set(words)];
}

/**
 * Account avatar and popover (redesign spec §3.2; there is no profile page). The panel shows the
 * user's own name (SDD-09 §4.2: own name only), role label and roles, and "Sign out", which runs
 * the existing sign-out: clear the query cache, then `auth.signOut()`. It closes on Esc (focus
 * back to the avatar), on an outside click or focus leaving it, and on route change.
 */
export function AccountMenu({ me }: { me: MeData }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const { pathname } = useLocation();
  const auth = useAuth();
  const qc = useQueryClient();
  const name = me.display_name?.trim() || me.pseudonym;
  const roles = sessionRoles(me);

  // Route change closes the popover.
  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    if (!open) return;
    panel.current?.focus();
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        e.preventDefault();
        setOpen(false);
        trigger.current?.focus();
      }
    }
    function onPointer(e: PointerEvent | MouseEvent) {
      if (!wrap.current?.contains(e.target as Node)) setOpen(false);
    }
    // Focus leaving the popover (Tab past Sign out) closes it.
    function onFocusOut(e: FocusEvent) {
      const next = e.relatedTarget as Node | null;
      if (next && !wrap.current?.contains(next)) setOpen(false);
    }
    const box = wrap.current;
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onPointer);
    box?.addEventListener('focusout', onFocusOut);
    return () => {
      box?.removeEventListener('focusout', onFocusOut);
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onPointer);
    };
  }, [open]);

  return (
    <div className="account" ref={wrap}>
      <button
        ref={trigger}
        type="button"
        className="account-trigger"
        aria-label={`Account: ${name}`}
        aria-haspopup="true"
        aria-expanded={open}
        aria-controls={open ? `${id}-panel` : undefined}
        onClick={() => setOpen((o) => !o)}
      >
        <span className="avatar" aria-hidden="true">
          {initials(me.display_name, me.pseudonym)}
        </span>
      </button>
      {open ? (
        <div
          ref={panel}
          id={`${id}-panel`}
          className="account-panel"
          role="dialog"
          aria-label="Account"
          tabIndex={-1}
        >
          <div className="account-who">
            <span className="avatar lg" aria-hidden="true">
              {initials(me.display_name, me.pseudonym)}
            </span>
            <div className="account-who-text">
              <p className="account-name">{name}</p>
              <p className="account-role">{me.role_label}</p>
            </div>
          </div>
          <div className="account-roles">
            <p className="account-roles-label" id={`${id}-roles`}>
              Roles
            </p>
            <ul className="plain-list account-role-pills" aria-labelledby={`${id}-roles`}>
              {roles.map((r) => (
                <li key={r} className="pill pill-neutral">
                  {r}
                </li>
              ))}
            </ul>
          </div>
          <button
            type="button"
            className="tm-btn btn-ghost account-signout"
            onClick={() => {
              qc.clear();
              void auth.signOut();
            }}
          >
            <SignOutIcon />
            Sign out
          </button>
        </div>
      ) : null}
    </div>
  );
}
