import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { scenario } from '../mocks/handlers';
import { findH1, renderApp } from '../test/renderApp';

describe('Skills (board Skills)', () => {
  it('filters by role chip with aria-pressed and keeps it in the URL', async () => {
    const user = userEvent.setup();
    const { router } = renderApp('/skills', { user: 'viewer' });
    await findH1(/AI skills, one for every step of delivery/);
    const group = screen.getByRole('group', { name: 'Filter by role' });
    const chip = await within(group).findByRole('button', { name: 'Security' });
    await user.click(chip);
    expect(chip).toHaveAttribute('aria-pressed', 'true');
    await waitFor(() => expect(router.state.location.search).toBe('?role=security'));
    expect(await screen.findByText('Threat model')).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText('Implement')).toBeNull());
  });

  it('shows the empty state that says what to do next', async () => {
    renderApp('/skills?q=zzzz-nothing', { user: 'viewer' });
    expect(await screen.findByText('No skills match')).toBeInTheDocument();
    expect(screen.getByText('Try another word, or clear the role filter.')).toBeInTheDocument();
  });

  it('Business cards show outputs; Engineer cards show id, version and first-try', async () => {
    renderApp('/skills?role=security', { user: 'viewer' });
    expect(await screen.findByText('Output: threat-model.v1')).toBeInTheDocument();
    expect(screen.queryByText(/first-try/)).toBeNull();
  });

  it('engineers see drafts with a Draft badge and the version chip', async () => {
    renderApp('/skills?role=delivery-manager', { user: 'engineer' });
    expect(await screen.findByText('Release notes')).toBeInTheDocument();
    expect(screen.getByText('Draft')).toBeInTheDocument();
    expect(screen.getByText('estimate-review v1.0.0')).toBeInTheDocument();
  });

  it('the business view of an engineer hides drafts', async () => {
    renderApp('/skills?role=delivery-manager', { user: 'engineer', view: 'business' });
    expect(await screen.findByText('Estimate review')).toBeInTheDocument();
    expect(screen.queryByText('Release notes')).toBeNull();
  });

  it('Business view ends the card grid with coming-soon cards that are not links', async () => {
    renderApp('/skills?role=security', { user: 'viewer' });
    expect(await screen.findByText('Threat model')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Coming soon' })).toBeNull();
    const cards = within(screen.getByRole('region', { name: 'Skill catalogue' })).getAllByRole(
      'listitem',
    );
    const soon = cards.filter((c) => within(c).queryByText('Coming soon'));
    expect(soon).toHaveLength(7);
    expect(cards.slice(-7)).toEqual(soon);
    soon.forEach((c) => expect(within(c).queryByRole('link')).toBeNull());
    expect(within(soon[0]!).getByText('Dependency vulnerability review')).toBeInTheDocument();
    expect(screen.getByText(/plus 7 skills coming soon/)).toBeInTheDocument();
  });

  it('coming-soon skills follow the search; none shows when nothing matches', async () => {
    renderApp('/skills?q=rollback', { user: 'viewer' });
    expect(await screen.findByText('Rollback plan')).toBeInTheDocument();
    expect(screen.queryByText('Incident postmortem')).toBeNull();
  });

  it('shows the empty state when neither live nor coming-soon skills match', async () => {
    renderApp('/skills?q=zzzz-nothing', { user: 'viewer' });
    expect(await screen.findByText('No skills match')).toBeInTheDocument();
    expect(screen.queryByText('Coming soon')).toBeNull();
  });

  it('Engineer view adds coming-soon rows at the end of the same table', async () => {
    renderApp('/skills?role=devops', { user: 'engineer' });
    const table = await screen.findByRole('table', { name: 'Skills' });
    await within(table).findByText('Incident postmortem');
    expect(screen.queryByRole('table', { name: 'Coming-soon skills' })).toBeNull();
    const rows = within(table).getAllByRole('row').slice(1);
    const soon = rows.filter((r) => within(r).queryByText('Coming soon'));
    expect(soon).toHaveLength(7);
    expect(rows.slice(-7)).toEqual(soon);
    soon.forEach((r) => expect(within(r).queryByRole('link')).toBeNull());
  });
});

describe('Skill detail (board SkillDetail)', () => {
  it('engineer tabs follow the WAI-ARIA tabs pattern with arrow keys', async () => {
    const user = userEvent.setup();
    renderApp('/skills/threat-model', { user: 'engineer' });
    await findH1('Threat model');
    const tabs = screen.getByRole('tablist', { name: 'Skill details' });
    const first = within(tabs).getByRole('tab', { name: 'Inputs and outputs' });
    expect(first).toHaveAttribute('aria-selected', 'true');
    first.focus();
    await user.keyboard('{ArrowRight}');
    const quality = within(tabs).getByRole('tab', { name: 'Quality' });
    expect(quality).toHaveFocus();
    // The tab lives in the URL (?tab=); with the data router and lazy routes, setSearchParams
    // is a navigation that commits a tick after the key press, so wait for the selection.
    await waitFor(() => expect(quality).toHaveAttribute('aria-selected', 'true'));
    expect(
      await screen.findByText('Top reasons a step did not pass first time'),
    ).toBeInTheDocument();
    expect(screen.getByRole('tabpanel')).toBeInTheDocument();
    await user.keyboard('{End}');
    await waitFor(() =>
      expect(within(tabs).getByRole('tab', { name: 'Used in workflows' })).toHaveAttribute(
        'aria-selected',
        'true',
      ),
    );
    expect(await screen.findByText(/Step 6 of 11, after the G-design gate/)).toBeInTheDocument();
  });

  it('business view shows why clients care and the role that runs it', async () => {
    renderApp('/skills/threat-model', { user: 'viewer' });
    await findH1('Threat model');
    expect(screen.getByText('Why clients care')).toBeInTheDocument();
    // pod.v2 pods list skill areas as text, so a skill no longer links to a pod
    expect(screen.queryByRole('link', { name: 'See the pod' })).toBeNull();
    expect(screen.getAllByText(/^Run by the .+ agent\.$/).length).toBeGreaterThan(0);
    expect(screen.queryByRole('tablist')).toBeNull();
  });

  it('an unknown skill shows the error card with the code', async () => {
    renderApp('/skills/no-such-skill', { user: 'viewer' });
    await findH1('Skill not available');
    expect(screen.getByText('E-API-04')).toBeInTheDocument();
    expect(screen.getByText(/Request id/)).toBeInTheDocument();
  });
});

describe('states', () => {
  it('Business numbers show No data yet when the API returns nulls (TC-POR-004)', async () => {
    scenario.empty = true;
    renderApp('/insights', { user: 'viewer' });
    await findH1('Results you can share with clients');
    expect((await screen.findAllByText('No data yet')).length).toBeGreaterThan(0);
    expect(screen.queryByText('82%')).toBeNull();
  });

  it('shows the behind banner with the last event time (TC-POR-005)', async () => {
    scenario.behind = true;
    renderApp('/', { user: 'viewer' });
    await findH1();
    expect(
      await screen.findByText(/Insights are behind; last event received at/),
    ).toBeInTheDocument();
    expect(
      screen.getAllByRole('status').some((s) => s.textContent?.includes('Insights are behind')),
    ).toBe(true);
  });

  it('no banner when insights are current', async () => {
    renderApp('/', { user: 'viewer' });
    await findH1();
    await waitFor(() => expect(screen.queryByText(/Insights are behind/)).toBeNull());
  });
});

describe('Run detail (board RunDetail)', () => {
  it('shows the check record and links the question file instead of question text (RD-3)', async () => {
    const user = userEvent.setup();
    renderApp('/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD', { user: 'engineer' });
    await findH1(/run_01J9ZK2M/);
    // The check record opens in a dialog from the step's View control (redesign spec §7.5).
    await user.click(await screen.findByRole('button', { name: /View check record for design/ }));
    expect(
      await screen.findByRole('heading', { name: 'Check record · design' }),
    ).toBeInTheDocument();
    await user.keyboard('{Escape}');
    const link = screen.getByRole('link', { name: 'Read and answer in open-questions.md' });
    expect(link.getAttribute('href')).toMatch(
      /runs\/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD\/open-questions\.md$/,
    );
    expect(screen.getByText(/Q-01 · blocking/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /View check record for impact-analysis/ }));
    expect(
      screen.getByRole('heading', { name: 'Check record · impact-analysis' }),
    ).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(screen.getAllByText('Waiting').length).toBeGreaterThan(0);
    expect(screen.getByRole('heading', { name: 'Needs input at design' })).toBeInTheDocument();
    expect(screen.queryByText('Live')).toBeNull(); // nothing moves on a paused run
  });

  it('shows where a running run stands, and the motion can be paused', async () => {
    const user = userEvent.setup();
    renderApp('/runs/run_01J9ZM7A2B3C4D5E6F7G8H9JM7', { user: 'engineer' });
    await findH1(/run_01J9ZM7A/);
    expect(
      await screen.findByRole('heading', { name: 'Claude is working on unit-test' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: 'Progress: 3 of 6 steps done, step 4 running, 2 waiting' }),
    ).toBeInTheDocument();
    const steps = screen.getByRole('list', { name: 'Steps of this run' });
    const current = within(steps)
      .getAllByRole('listitem')
      .filter((li) => li.getAttribute('aria-current') === 'step');
    expect(current.map((li) => li.textContent)).toEqual(['4unit-testRunning']);
    expect(screen.getByText('None needed. Claude is working.')).toBeInTheDocument();
    expect(screen.getByText('Passed after 1 retry')).toBeInTheDocument();
    expect(screen.getByText('implement sent back for a retry')).toBeInTheDocument();
    expect(screen.getByText('No pull request yet. It opens after step 6.')).toBeInTheDocument();
    expect(document.querySelector('.run-motion')).not.toBeNull();
    await user.click(screen.getByRole('button', { name: 'Pause motion' }));
    expect(document.querySelector('.run-motion')).toBeNull();
  });

  it('leaves the metrics out of a run that has none', async () => {
    renderApp('/runs/run_01J8WA1B2C3D4E5F6G7H8J9KW1', { user: 'engineer' });
    await findH1(/run_01J8WA1B/);
    expect(await screen.findByRole('heading', { name: 'Pull requests' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Run metrics' })).toBeNull();
    expect(screen.queryByRole('columnheader', { name: 'AI time' })).toBeNull();
  });

  it('names the pack signer and the PR reviewers only when names are shown', async () => {
    const user = userEvent.setup();
    renderApp('/runs/run_01J8XZ9H0J1K2M3N4P5Q6R7SZ9', { user: 'lead' });
    await findH1(/run_01J8XZ9H/);
    expect(await screen.findByText(/signed by eng-7a1c, tech lead/)).toBeInTheDocument();
    let reviewers = screen.getByRole('list', { name: 'Reviewers of orders-api #77' });
    expect(
      within(reviewers)
        .getAllByRole('listitem')
        .map((li) => li.textContent),
    ).toEqual(['eng-7a1cApproved', 'Reviewer 1Commented']);
    // Reviewed before reviewers were stored: the list is marked as possibly partial.
    expect(screen.getByText('Earlier reviews not recorded')).toBeInTheDocument();
    await user.click(screen.getByRole('checkbox', { name: /Show names/ }));
    expect(await screen.findByText(/signed by Morgan Demo, tech lead/)).toBeInTheDocument();
    reviewers = screen.getByRole('list', { name: 'Reviewers of orders-api #77' });
    expect(
      within(reviewers)
        .getAllByRole('listitem')
        .map((li) => li.textContent),
    ).toEqual(['Morgan DemoApproved', '@client-reviewerCommented']);
  });

  it('shows who is asked to review an open PR', async () => {
    renderApp('/runs/run_01J8XQ1R2S3T4V5W6X7Y8Z9AQ1', { user: 'engineer' });
    await findH1(/run_01J8XQ1R/);
    const reviewers = await screen.findByRole('list', { name: 'Reviewers of orders-api #482' });
    expect(
      within(reviewers)
        .getAllByRole('listitem')
        .map((li) => li.textContent),
    ).toEqual(['eng-7a1cReview requested · was changes requested', 'eng-91c0Review requested']);
    expect(screen.queryByText('Earlier reviews not recorded')).toBeNull();
  });

  it('shows run metrics per step and for the run (D1)', async () => {
    const user = userEvent.setup();
    renderApp('/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD', { user: 'engineer' });
    await findH1(/run_01J9ZK2M/);
    expect(await screen.findByRole('heading', { name: 'Run metrics' })).toBeInTheDocument();
    const steps = screen.getByRole('table', { name: 'Step details' });
    expect(within(steps).getByRole('columnheader', { name: 'AI time' })).toBeInTheDocument();
    expect(within(steps).getAllByText('3.6 min').length).toBeGreaterThan(0);
    expect(within(steps).getByText('+6.3 min wait')).toBeInTheDocument();
    // Per-step metrics are in the check record dialog.
    await user.click(screen.getByRole('button', { name: /View check record for design/ }));
    expect(screen.getByRole('heading', { name: 'Metrics · 1 attempt' })).toBeInTheDocument();
    expect(
      screen.getByText(/Steps only; the run loop between attempts is not counted/),
    ).toBeInTheDocument();
    expect(screen.getAllByText('Engineer wait')).toHaveLength(2); // step panel and run card
  });
});

describe('Run detail: check record dialog and activity (redesign spec §7.5)', () => {
  it('opens from View, moves with Previous/Next and the arrow keys, closes on Esc and returns focus', async () => {
    const user = userEvent.setup();
    renderApp('/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD', { user: 'engineer' });
    await findH1(/run_01J9ZK2M/);
    // No record is shown until the viewer asks for one.
    expect(screen.queryByRole('dialog')).toBeNull();
    const view = await screen.findByRole('button', { name: /View check record for design/ });
    expect(view).toHaveAttribute('aria-haspopup', 'dialog');
    await user.click(view);
    const dialog = screen.getByRole('dialog', { name: 'Check record · design' });
    expect(dialog).toHaveAttribute('aria-modal', 'true');
    expect(within(dialog).getByRole('button', { name: 'Close check record' })).toHaveFocus();
    // design is the last step with a record: Next is disabled, Previous goes back one.
    expect(within(dialog).getByRole('button', { name: 'Next step' })).toBeDisabled();
    await user.click(within(dialog).getByRole('button', { name: 'Previous step' }));
    expect(screen.getByRole('dialog')).not.toHaveAccessibleName('Check record · design');
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('dialog', { name: 'Check record · design' })).toBeInTheDocument();
    // Tab stays inside the dialog.
    for (let i = 0; i < 6; i += 1) await user.tab();
    expect(screen.getByRole('dialog').contains(document.activeElement)).toBe(true);
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(view).toHaveFocus();
  });

  it('closes with the close button and returns focus to the View that opened it', async () => {
    const user = userEvent.setup();
    renderApp('/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD', { user: 'engineer' });
    await findH1(/run_01J9ZK2M/);
    const view = await screen.findByRole('button', {
      name: /View check record for impact-analysis/,
    });
    await user.click(view);
    await user.click(screen.getByRole('button', { name: 'Close check record' }));
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(view).toHaveFocus();
  });

  it('closes on a backdrop click, not on a click inside the dialog', async () => {
    const user = userEvent.setup();
    renderApp('/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD', { user: 'engineer' });
    await findH1(/run_01J9ZK2M/);
    const view = await screen.findByRole('button', { name: /View check record for design/ });
    await user.click(view);
    const dialog = screen.getByRole('dialog', { name: 'Check record · design' });
    await user.click(within(dialog).getByRole('heading', { name: 'Check record · design' }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    await user.click(dialog.parentElement as HTMLElement);
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(view).toHaveFocus();
  });

  it('locks the page scroll while open; the record scrolls inside the dialog', async () => {
    const user = userEvent.setup();
    renderApp('/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD', { user: 'engineer' });
    await findH1(/run_01J9ZK2M/);
    expect(document.body.style.overflow).toBe('');
    await user.click(await screen.findByRole('button', { name: /View check record for design/ }));
    const dialog = screen.getByRole('dialog', { name: 'Check record · design' });
    expect(document.body.style.overflow).toBe('hidden');
    const content = within(dialog).getByRole('region', { name: 'Check record details' });
    expect(content).toHaveClass('record-scroll');
    expect(content).toHaveAttribute('tabindex', '0');
    await user.keyboard('{Escape}');
    expect(document.body.style.overflow).toBe('');
  });

  it('lists every activity item and scrolls inside the card past three', async () => {
    renderApp('/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD', { user: 'engineer' });
    await findH1(/run_01J9ZK2M/);
    const region = await screen.findByRole('region', { name: 'Activity, newest first' });
    expect(region).toHaveAttribute('tabindex', '0');
    expect(region).toHaveClass('run-feed-scroll');
    expect(within(region).getAllByRole('listitem').length).toBeGreaterThan(3);
    // No "Show all" toggle any more: nothing is hidden.
    expect(screen.queryByRole('button', { name: /Show all/ })).toBeNull();
  });
});

describe('Home: Engineer (board HomeEngineer)', () => {
  it('shows tiles, my runs and waiting items without question text', async () => {
    renderApp('/', { user: 'engineer' });
    await findH1('Good to see you, Avery');
    expect(await screen.findByText('1 question · 1 approval')).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'My recent runs' })).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: 'Open open-questions.md' }).length).toBe(1);
    expect(await screen.findByText('Skills for your role · Developer')).toBeInTheDocument();
  });
});

describe('Pods', () => {
  it('Pod builder is the static Phase 3 notice with no API call', async () => {
    renderApp('/pods/builder', { user: 'viewer' });
    await findH1('Build your own pod');
    expect(screen.getByText(/Phase 3 preview, not in Release 1/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Save pod/ })).toBeNull();
  });

  it('Pod builder in the Engineer view is the same static notice', async () => {
    renderApp('/pods/builder', { user: 'engineer' });
    await findH1('Build a pod');
    expect(screen.getByText(/Phase 3 preview, not in Release 1/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Back to pods' })).toHaveAttribute('href', '/pods');
  });

  it('a pod one-pager prints the internal-only label and the pod data', async () => {
    renderApp('/pods/qa-agentic-workflow-pod/one-pager', { user: 'viewer' });
    expect(await screen.findByText('Internal only')).toBeInTheDocument();
    await findH1('QA Agentic Workflow Pod');
    expect(screen.getByRole('button', { name: 'Print or save as PDF' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Who is in the pod' })).toBeInTheDocument();
    expect(await screen.findByText('Performance Engineer')).toBeInTheDocument();
    expect(
      screen.getByText(
        'Challenges validating AI applications for accuracy, reliability and safety.',
      ),
    ).toBeInTheDocument();
    expect(screen.getByText(/^Truminds Software Systems · /)).toBeInTheDocument();
  });

  it('the engineer pod page shows neither active runs nor a fit check', async () => {
    renderApp('/pods/application-modernization-pod', { user: 'engineer' });
    await findH1('Enterprise Application Modernization Pod');
    expect(screen.queryByText('Active runs of this pod')).toBeNull();
    expect(screen.queryByText('Fit check')).toBeNull();
  });

  it('the shared capability map never shows pilot skills', async () => {
    renderApp('/insights/capability-map/share', { user: 'viewer' });
    await findH1('What Truminds AI delivers');
    expect(
      await screen.findByRole('table', { name: /Production skills by role/ }),
    ).toBeInTheDocument();
    expect(screen.queryByText(/pilot/i)).toBeNull();
  });
});

describe('Insights > Engineering > Skill performance: search on skill and version', () => {
  const ALL = [
    'requirement-review',
    'design',
    'implement',
    'unit-test',
    'threat-model',
    'test-automation',
  ];
  const skillsShown = () =>
    within(screen.getByRole('table'))
      .queryAllByRole('link')
      .map((a) => a.textContent)
      .filter((t) => t && !/open/.test(t));
  const searchBox = () => screen.findByRole('searchbox', { name: 'Search by skill or version' });

  it('filters the table by skill and by version as you type, and keeps it in the URL', async () => {
    const user = userEvent.setup();
    const { router } = renderApp('/insights/engineering/skills', {
      user: 'lead',
      view: 'engineer',
    });
    const box = await searchBox();
    await screen.findByRole('link', { name: 'design' });
    expect(skillsShown()).toEqual(ALL);

    await user.type(box, 'design');
    expect(skillsShown()).toEqual(['design']);
    expect(screen.getByText('Showing 1 of 6 skill versions')).toBeInTheDocument();
    await waitFor(() => expect(router.state.location.search).toBe('?skill_q=design'));

    await user.clear(box);
    await user.type(box, '0.9');
    expect(skillsShown()).toEqual(['test-automation']);

    await user.clear(box);
    await user.type(box, 'test');
    expect(skillsShown()).toEqual(['unit-test', 'test-automation']);
    await user.type(box, ' 1');
    expect(skillsShown()).toEqual(['unit-test']);

    await user.clear(box);
    await user.type(box, 'review@^1.2');
    expect(skillsShown()).toEqual(['requirement-review']);
  });

  it('follows the URL when it changes from elsewhere (back, forward, a link)', async () => {
    const { router } = renderApp('/insights/engineering/skills', {
      user: 'lead',
      view: 'engineer',
    });
    const box = await searchBox();
    await screen.findByRole('link', { name: 'design' });
    await act(() => router.navigate('/insights/engineering/skills?skill_q=unit'));
    await waitFor(() => expect(box).toHaveValue('unit'));
    expect(skillsShown()).toEqual(['unit-test']);
  });

  it('opens with the search from the URL', async () => {
    renderApp('/insights/engineering/skills?skill_q=1.0', { user: 'lead', view: 'engineer' });
    expect(await searchBox()).toHaveValue('1.0');
    await screen.findByRole('link', { name: 'threat-model' });
    expect(skillsShown()).toEqual(['implement', 'unit-test', 'threat-model']);
  });

  it('says when nothing matches and Clear search brings every row back', async () => {
    const user = userEvent.setup();
    const { router } = renderApp('/insights/engineering/skills?skill_q=deploy', {
      user: 'lead',
      view: 'engineer',
    });
    expect(await screen.findByText(/No skill or version matches “deploy”/)).toBeInTheDocument();
    expect(screen.getByText('Showing 0 of 6 skill versions')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Clear search' }));
    expect(await searchBox()).toHaveFocus();
    expect(skillsShown()).toEqual(ALL);
    await waitFor(() => expect(router.state.location.search).toBe(''));
  });
});

describe('Clients, projects and systems show by name outside the admin screens (C-09)', () => {
  const main = () => screen.getByRole('main');

  it('Home: Engineer lists my systems by name, not by code', async () => {
    renderApp('/', { user: 'engineer' });
    await findH1('Good to see you, Avery');
    const card = await screen.findByRole('region', { name: 'My systems' });
    expect(await within(card).findByText('Order tracking')).toBeInTheDocument();
    expect(within(card).queryByText('SYS-ORD')).toBeNull();
  });

  it('Monitoring filters and runs show names; the filter still sends codes', async () => {
    const user = userEvent.setup();
    const { router } = renderApp('/insights/engineering/runs', { user: 'lead', view: 'engineer' });
    await findH1('Monitoring');
    const project = screen.getByLabelText('Project');
    expect(
      within(project)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['All my projects', 'Customer portal', 'Warehouse devices']);
    const system = screen.getByLabelText('System');
    const labels = within(system)
      .getAllByRole('option')
      .map((o) => o.textContent);
    // SYS-INV was made before names existed, so it shows its code until an admin names it.
    expect(labels).toEqual(['All systems', 'Order tracking', 'Ticket desk', 'SYS-INV']);
    const table = await screen.findByRole('table');
    expect(within(table).getAllByText('Order tracking').length).toBeGreaterThan(0);
    expect(within(table).queryByText('SYS-ORD')).toBeNull();
    await user.selectOptions(project, 'PRJ-07');
    await waitFor(() => expect(router.state.location.search).toContain('project=PRJ-07'));
    expect(main()).not.toHaveTextContent('PRJ-07');
  });

  it('Monitoring health lists packs by system name', async () => {
    renderApp('/insights/engineering/health', { user: 'lead', view: 'engineer' });
    await findH1('Monitoring');
    expect(await screen.findByText(/systems have a fresh pack/)).toBeInTheDocument();
    expect(screen.getAllByText('Ticket desk').length).toBeGreaterThan(0);
    expect(within(main()).queryByText('SYS-TKT')).toBeNull();
  });

  it('Run detail names the system in the header', async () => {
    renderApp('/runs/run_01J9ZK2M4Q8X7T3B5N6R0VWYCD', { user: 'engineer' });
    await findH1(/run_01J9ZK2M/);
    expect(await screen.findByText(/system Order tracking/)).toBeInTheDocument();
    expect(main()).not.toHaveTextContent('SYS-ORD');
  });

  it('Improvement report names in-scope systems from the codes it stores', async () => {
    renderApp('/insights/skills/design/improvement', { user: 'lead', view: 'engineer' });
    expect(await screen.findAllByText(/Order tracking ·/)).not.toHaveLength(0);
    expect(main()).not.toHaveTextContent('SYS-ORD');
  });
});
