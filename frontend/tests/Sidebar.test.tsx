import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { Sidebar } from '@/components/layout/Sidebar';

const { useAuthMock } = vi.hoisted(() => ({ useAuthMock: vi.fn() }));

vi.mock('@/hooks/useAuth', () => ({ useAuth: useAuthMock }));

const allPermissions = [
  'events.read',
  'telemetry.read',
  'integrations.read',
  'identities.read',
  'assets.read',
  'rules.read',
  'alerts.read',
  'incidents.read',
  'response.read',
  'intel.read',
  'graph.read',
  'ai.read',
  'users.read',
];

function renderSidebar() {
  return render(
    <MemoryRouter>
      <Sidebar />
    </MemoryRouter>,
  );
}

describe('shell navigation', () => {
  beforeEach(() => {
    useAuthMock.mockReturnValue({
      status: 'authenticated',
      user: { permissions: allPermissions },
      tokens: { accessToken: 'memory', csrfToken: 'csrf' },
      denial: null,
      mfaChallenge: null,
    });
  });

  it('exposes only working destinations with an accessible navigation landmark', () => {
    renderSidebar();

    const nav = screen.getByRole('navigation', { name: 'Primary navigation' });
    const links = within(nav).getAllByRole('link');

    expect(links.map((link) => link.textContent)).toEqual([
      'Overview',
      'Live Events',
      'Telemetry Health',
      'Integrations',
      'Directory Sync',
      'Identities',
      'Assets',
      'Windows Endpoints',
      'Lab Authorization',
      'Detection Rules',
      'Alerts',
      'Incidents',
      'Response Simulation',
      'Coverage',
      'Detection Workbench',
      'Threat Intelligence',
      'System Health',
      'Administration',
      'Identity Risk',
      'Correlation Graph',
      'Attack Timeline',
      'Privileged Exposure',
      'AI Investigations',
    ]);
    expect(within(nav).getByText('Detection Rules')).toBeInTheDocument();
  });

  it('hides destinations requiring permissions the operator does not hold', () => {
    useAuthMock.mockReturnValue({
      status: 'authenticated',
      user: { permissions: ['rules.read'] },
      tokens: { accessToken: 'memory', csrfToken: 'csrf' },
      denial: null,
      mfaChallenge: null,
    });
    renderSidebar();

    const nav = screen.getByRole('navigation', { name: 'Primary navigation' });
    expect(
      within(nav)
        .getAllByRole('link')
        .map((link) => link.textContent),
    ).toEqual(['Detection Rules', 'Coverage', 'Detection Workbench', 'System Health']);
  });
});
