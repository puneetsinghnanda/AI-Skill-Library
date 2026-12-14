import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { roleInitials, skillSummaryShort } from '../content/pods';
import { POD_ROWS } from '../mocks/fixtures';
import { findH1, renderApp } from '../test/renderApp';

/** The five pods in catalogue order, as pods/<id>/pod.yaml defines them (docs/pods-change). */
const NAMES = [
  'Enterprise Application Modernization Pod',
  'Enterprise AI Engineering Pod',
  'Embedding Agentic Workflow Pod',
  'Digital Twin Workflow Pod',
  'QA Agentic Workflow Pod',
];

describe('Pods (pod.v2)', () => {
  it('the Business list renders the five pods from data, in catalogue order', async () => {
    renderApp('/pods', { user: 'viewer' });
    await findH1('Forward-deployed AI engineering teams');
    const all = await screen.findByRole('region', { name: 'Pick the team for the problem' });
    await within(all).findByRole('heading', { name: NAMES[0] });
    const names = within(all)
      .getAllByRole('heading', { level: 2 })
      .map((h) => h.textContent);
    expect(names).toEqual(['Pick the team for the problem', ...NAMES, 'Build your own pod']);
    expect(within(all).getAllByText(/Team:/)).toHaveLength(5);
    expect(
      within(all).getByText('Assemble roles and skills into a custom pod. Coming in Phase 3.'),
    ).toBeInTheDocument();
    expect(within(all).getByRole('link', { name: /Preview the builder/ })).toHaveAttribute(
      'href',
      '/pods/builder',
    );
    expect(screen.queryByText('Draft')).toBeNull();
    expect(screen.queryByText('First-try pass')).toBeNull();
  });

  it('the Engineer list shows each team and its skill areas', async () => {
    renderApp('/pods', { user: 'engineer' });
    await findH1('Pods');
    for (const n of NAMES) expect(await screen.findByRole('heading', { name: n })).toBeVisible();
    expect(screen.getAllByText('Team · 8 roles')).toHaveLength(1); // Digital Twin
    expect(screen.getByText('Telemetry processing')).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: /^View pod/ })).toHaveLength(5);
  });

  it('Home pod tabs follow catalogue order and switch with the keyboard', async () => {
    const user = userEvent.setup();
    renderApp('/', { user: 'viewer' });
    const tabs = await screen.findByRole('tablist', { name: 'Pods' });
    const tab = within(tabs).getAllByRole('tab');
    expect(tab.map((t) => t.textContent)).toEqual([
      'Application Modernization',
      'Enterprise AI Engineering',
      'Agentic Workflow',
      'Digital Twin',
      'QA Agentic Workflow',
    ]);
    expect(await screen.findByRole('heading', { name: NAMES[0] })).toBeInTheDocument();
    expect(await screen.findByText('+ 3 more')).toBeInTheDocument();
    tab[0]!.focus();
    await user.keyboard('{ArrowRight}');
    expect(tab[1]).toHaveAttribute('aria-selected', 'true');
    expect(tab[1]).toHaveFocus();
    await user.keyboard('{End}');
    expect(tab[4]).toHaveAttribute('aria-selected', 'true');
    expect(
      await screen.findByRole('heading', { name: 'QA Agentic Workflow Pod' }),
    ).toBeInTheDocument();
    expect(await screen.findByText('+ 4 more')).toBeInTheDocument(); // 7 problems, 3 shown
    expect(
      screen.getByRole('link', { name: /^View pod.*QA Agentic Workflow Pod$/ }),
    ).toHaveAttribute('href', '/pods/qa-agentic-workflow-pod');
    await user.keyboard('{Home}');
    expect(tab[0]).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{ArrowLeft}');
    expect(tab[4]).toHaveAttribute('aria-selected', 'true');
    const panel = screen.getByRole('tabpanel');
    expect(
      within(panel).getByText(
        /^Reusable skills for requirement analysis, test case generation, UI\/API automation, regression testing, defect analysis and release validation$/,
      ),
    ).toBeInTheDocument();
  });

  it('Business pod detail shows the team, the skill library and the problems', async () => {
    renderApp('/pods/digital-twin-workflow-pod', { user: 'viewer' });
    await findH1('Digital Twin Workflow Pod');
    expect(
      screen.getByRole('heading', { name: '8 roles, one forward-deployed team' }),
    ).toBeInTheDocument();
    const roles = screen
      .getAllByRole('listitem')
      .filter((li) => li.classList.contains('pod-role-card'));
    expect(roles).toHaveLength(8);
    expect(within(roles[0]!).getByText('Leads the pod')).toBeInTheDocument();
    expect(within(roles[1]!).queryByText('Leads the pod')).toBeNull();
    expect(
      within(screen.getByRole('list', { name: 'Skill areas' })).getAllByRole('listitem'),
    ).toHaveLength(6);
    expect(screen.getByRole('heading', { name: 'Built for these problems' })).toBeInTheDocument();
    expect(
      screen.getByText('Reactive maintenance and inefficient asset utilization.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Download one-pager' })).toHaveAttribute(
      'href',
      '/pods/digital-twin-workflow-pod/one-pager',
    );
    expect(
      screen.getByRole('heading', {
        name: 'Bring the Digital Twin Workflow Pod to your organisation',
      }),
    ).toBeInTheDocument();
    for (const gone of ['People accountable', 'How the pod works', 'Track record', 'Good fit when'])
      expect(screen.queryByText(gone)).toBeNull();
  });

  it('Engineer pod detail: lead label, skills link, problems, and no runs yet', async () => {
    renderApp('/pods/qa-agentic-workflow-pod', { user: 'engineer' });
    await findH1('QA Agentic Workflow Pod');
    expect(screen.getByText('7 roles')).toBeInTheDocument();
    expect(screen.getAllByText('Leads the pod')).toHaveLength(1);
    expect(screen.getByRole('link', { name: 'Browse skills' })).toHaveAttribute('href', '/skills');
    expect(await screen.findByText('None in your systems.')).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'System' })).toBeInTheDocument();
    expect(screen.queryByText(/\/truminds:run/)).toBeNull();
  });

  it('a removed pod id shows the not-found state', async () => {
    renderApp('/pods/brownfield-change-pod', { user: 'engineer' });
    await findH1('Pod not available');
    await waitFor(() => expect(screen.getByText('E-API-04')).toBeInTheDocument());
  });
});

describe('pod presentation helpers', () => {
  it('initials follow the design rule for every role', () => {
    const want: Record<string, string> = {
      'Forward Deployed Engineering (FDE) Lead': 'FL',
      'FDE Solution Architect': 'FS',
      'AI Modernization Engineer': 'AM',
      'QA / Validation Engineer': 'QV',
      'AI/ML Engineer': 'AM',
      'IoT & Edge AI Engineer': 'IE',
      'AI Platform & MLOps Engineer': 'AP',
      'Performance Engineer': 'PE',
      'AI Engineer': 'AI',
      'QA Engineer': 'QA',
    };
    for (const [role, ini] of Object.entries(want)) expect(roleInitials(role)).toBe(ini);
  });

  it('the Home line drops the "embedded into" tail of the summary', () => {
    const s = POD_ROWS[0]!.skill_library.summary;
    expect(s).toContain(' — embedded into');
    expect(skillSummaryShort(s)).toBe(
      'Reusable skills for assessment, architecture, code modernization, development, deployment and validation',
    );
  });
});
