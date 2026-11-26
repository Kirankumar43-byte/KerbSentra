import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import type * as ReactRouterDom from 'react-router-dom';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

import { IdentityRiskProfilePage } from '@/features/identity/IdentityRiskProfilePage';

const mocks = vi.hoisted(() => ({
  profile: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['identities.read'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    identityRiskProfile: mocks.profile,
  },
}));

vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof ReactRouterDom>();
  return {
    ...actual,
    useParams: () => ({ identityId: 'identity-1' }),
  };
});

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>{page}</MemoryRouter>
    </QueryClientProvider>,
  );
}

const profile = {
  identity_id: 'identity-1',
  identity_source: 'active_directory',
  display_name: 'Fixture Analyst',
  account_name: 'analyst',
  privileged_status: 'unknown',
  associated_assets: [],
  related_alert_count: 1,
  related_event_count: 4,
  current_score: 40,
  current_category: 'Elevated',
  risk_status: 'observed',
  sufficiency: 'limited',
  calculation_version: 'phase7-risk-v2',
  config_hash: 'config-hash-latest',
  last_calculated_at: '2026-11-26T10:00:00Z',
  last_activity_at: '2026-11-26T09:00:00Z',
  data_class: 'synthetic_fixture',
  data_source: 'synthetic_fixture',
  indicators: [],
  history: [
    {
      id: 'snapshot-1',
      score: 40,
      category: 'Elevated',
      status: 'observed',
      sufficiency: 'limited',
      calculation_version: 'phase7-risk-v2',
      config_hash: 'config-hash-v2',
      window_start: '2026-11-26T08:00:00Z',
      window_end: '2026-11-26T09:00:00Z',
      evidence_count: 2,
      calculated_at: '2026-11-26T09:00:00Z',
      indicators: [
        {
          key: 'failed_logon_volume',
          label: 'Failed logon volume',
          contribution: 10,
          reason: 'Stored failed logon volume exceeded the baseline.',
          evidence: [{ type: 'event', id: 'event-1' }],
          observation_kind: 'observed',
        },
      ],
    },
  ],
  evidence: [],
  limitations: ['Stored snapshots are not recomputed on read.'],
};

describe('Phase 10 risk history', () => {
  it('shows stored factor details, calculation version, and config hash', async () => {
    const user = userEvent.setup();
    mocks.profile.mockResolvedValue(profile);

    renderPage(<IdentityRiskProfilePage />);

    expect(await screen.findByText('config-hash-v2')).toBeInTheDocument();
    expect(screen.getAllByText('phase7-risk-v2').length).toBeGreaterThan(0);
    await user.click(screen.getByText('1 factor'));
    expect(screen.getByText('Failed logon volume · +10 · observed')).toBeInTheDocument();
    expect(screen.getByText('event:event-1')).toBeInTheDocument();
  });
});
