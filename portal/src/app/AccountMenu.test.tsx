/** Account popover (redesign spec §3.2): name, roles, sign out, Esc, outside click, focus. */
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { findH1, renderApp } from '../test/renderApp';

async function openMenu() {
  const user = userEvent.setup();
  const utils = renderApp('/', { user: 'engineer', onSignOut: utils_onSignOut });
  await findH1();
  const trigger = screen.getByRole('button', { name: 'Account: Avery Example' });
  return { user, utils, trigger };
}
const utils_onSignOut = vi.fn();

describe('account popover', () => {
  it('is closed until the avatar is pressed, then shows name, role label and session roles', async () => {
    const { user, trigger } = await openMenu();
    expect(trigger).toHaveAttribute('aria-haspopup', 'true');
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('dialog', { name: 'Account' })).toBeNull();
    await user.click(trigger);
    expect(trigger).toHaveAttribute('aria-expanded', 'true');
    const panel = screen.getByRole('dialog', { name: 'Account' });
    expect(within(panel).getByText('Avery Example')).toBeInTheDocument();
    expect(within(panel).getByText('Engineer · Tech lead')).toBeInTheDocument();
    const roles = within(panel).getByRole('list', { name: 'Roles' });
    expect(within(roles).getByText('Engineer')).toBeInTheDocument();
    expect(within(roles).getByText('Tech lead')).toBeInTheDocument();
    // Focus moves into the panel on open.
    expect(panel).toHaveFocus();
  });

  it('closes on Escape and returns focus to the avatar', async () => {
    const { user, trigger } = await openMenu();
    await user.click(trigger);
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog', { name: 'Account' })).toBeNull();
    expect(trigger).toHaveFocus();
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
  });

  it('closes on an outside click', async () => {
    const { user, trigger } = await openMenu();
    await user.click(trigger);
    await user.click(screen.getByRole('heading', { level: 1 }));
    expect(screen.queryByRole('dialog', { name: 'Account' })).toBeNull();
  });

  it('closes on route change', async () => {
    const { user, trigger, utils } = await openMenu();
    await user.click(trigger);
    await utils.router.navigate('/skills');
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Account' })).toBeNull());
  });

  it('Sign out runs the existing sign-out flow and clears the query cache', async () => {
    utils_onSignOut.mockClear();
    const { user, trigger, utils } = await openMenu();
    await user.click(trigger);
    expect(utils.queryClient.getQueryCache().getAll().length).toBeGreaterThan(0);
    await user.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(utils_onSignOut).toHaveBeenCalledTimes(1);
    expect(utils.queryClient.getQueryCache().getAll()).toHaveLength(0);
  });
});
