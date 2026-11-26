import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import type * as ReactRouterDom from 'react-router-dom';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { IdentityInvestigationPage } from '@/features/identity/IdentityInvestigationPage';
import { IdentityRiskOverviewPage } from '@/features/identity/IdentityRiskOverviewPage';
import { IdentityRiskProfilePage } from '@/features/identity/IdentityRiskProfilePage';

const mocks = vi.hoisted(() => ({
  overviewMock: vi.fn(),
  profileMock: vi.fn(),
  investigationMock: vi.fn(),
  recalculateMock: vi.fn(),
  graphMock: vi.fn(),
  replayMock: vi.fn(),
  timelineMock: vi.fn(),
  privilegeMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: {
      permissions: ['analytics.replay', 'identities.read', 'graph.read', 'events.read'],
    },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    identityRiskOverview: mocks.overviewMock,
    identityRiskProfile: mocks.profileMock,
    identityInvestigation: mocks.investigationMock,
    correlationGraph: mocks.graphMock,
    replayCorrelations: mocks.replayMock,
    timeline: mocks.timelineMock,
    privilegeExposure: mocks.privilegeMock,
    recalculateRisk: mocks.recalculateMock,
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

const analyticsOperationResult = {
  action: 'risk_recalculate',
  scope: 'all',
  identities_processed: 1,
  records_created: 1,
  limitations: [],
};

const overviewPayload = {
  items: [
    {
      identity_id: 'identity-1',
      identity_name: 'Fixture Analyst',
      data_class: 'synthetic_fixture',
      score: 84,
      category: 'High',
      status: 'observed',
      sufficiency: 'strong',
      calculated_at: '2026-11-25T10:00:00Z',
      top_indicators: ['auth_failures'],
    },
  ],
  next_cursor: null,
  limitations: ['Fixture risk data does not prove compromise.'],
};

const profilePayload = {
  identity_id: 'identity-1',
  identity_source: 'active_directory',
  display_name: 'Fixture Analyst',
  account_name: 'analyst',
  privileged_status: 'unknown',
  associated_assets: ['WS-01'],
  related_alert_count: 2,
  related_event_count: 12,
  current_score: 84,
  current_category: 'High',
  risk_status: 'observed',
  sufficiency: 'strong',
  calculation_version: '1.0.0',
  config_hash: 'config-hash-1',
  last_calculated_at: '2026-11-25T10:00:00Z',
  last_activity_at: '2026-11-25T10:00:00Z',
  data_class: 'synthetic_fixture',
  data_source: 'synthetic_fixture',
  indicators: [
    {
      key: 'auth_failures',
      label: 'Repeated authentication failures',
      contribution: 30,
      reason: 'Three failed logons were observed.',
      evidence: [{ type: 'event', id: 'event-1' }],
      observation_kind: 'observed',
    },
  ],
  history: [],
  evidence: [{ type: 'event', id: 'event-1' }],
  limitations: ['Fixture risk data does not prove compromise.'],
};

const privilegePayload = {
  identity_id: 'identity-1',
  identity_name: 'Fixture Analyst',
  privilege_status: 'verified',
  privilege_basis: [{ type: 'event', id: 'event-2' }],
  privilege_tier: 'domain_admin',
  assessment: 'Privileged membership was observed in stored events.',
  related_asset_ids: ['asset-1'],
  related_event_ids: ['event-2'],
  related_alert_ids: ['alert-1'],
  risk_score: 84,
  risk_category: 'High',
  data_class: 'synthetic_fixture',
  method_version: '1.0.0',
};

const investigationPayload = {
  identity_id: 'identity-1',
  identity_name: 'Fixture Analyst',
  risk: profilePayload,
  correlations: [
    {
      id: 'correlation-1',
      rule_id: 'KS-COR-001',
      rule_version: '1.0.0',
      basis: 'observed',
      strength: 'high',
      identity_id: 'identity-1',
      target_identity_id: null,
      asset_id: 'asset-1',
      window_start: '2026-11-25T09:00:00Z',
      window_end: '2026-11-25T10:00:00Z',
      identifiers: { source_ip: '10.10.10.10' },
      summary: 'Failed logons preceded a successful logon.',
      evidence_count: 2,
      data_class: 'synthetic_fixture',
      created_at: '2026-11-25T10:00:00Z',
      evidence: [
        {
          record_type: 'event',
          record_id: 'event-1',
          role: 'primary',
          summary: {},
        },
      ],
    },
  ],
  timeline: [],
  anomalies: [
    {
      id: 'anomaly-1',
      identity_id: 'identity-1',
      identity_name: 'Fixture Analyst',
      feature: 'events_per_day',
      method: 'mean_standard_deviation',
      method_version: '1.0.0',
      analysis_start: '2026-11-24T00:00:00Z',
      analysis_end: '2026-11-25T00:00:00Z',
      observed: { count: 9 },
      comparison: { mean: 2, threshold: 6 },
      reason: 'Unusually high event volume.',
      sufficiency: 'sufficient',
      evidence: [{ type: 'event', id: 'event-1' }],
      data_class: 'synthetic_fixture',
      detected_at: '2026-11-25T10:00:00Z',
      result_type: 'statistical',
    },
  ],
  privilege: privilegePayload,
  limitations: ['Fixture correlations do not prove an attack chain.'],
};

describe('Phase 7 identity risk pages', () => {
  afterEach(() => {
    mocks.overviewMock.mockReset();
    mocks.profileMock.mockReset();
    mocks.investigationMock.mockReset();
    mocks.recalculateMock.mockReset();
    mocks.graphMock.mockReset();
    mocks.replayMock.mockReset();
    mocks.timelineMock.mockReset();
    mocks.privilegeMock.mockReset();
  });

  it('renders identity risk overview and recalculates all identities', async () => {
    mocks.overviewMock.mockResolvedValue(overviewPayload);
    mocks.recalculateMock.mockResolvedValue(analyticsOperationResult);
    const user = userEvent.setup();

    renderPage(<IdentityRiskOverviewPage />);

    expect(await screen.findByText('Fixture Analyst')).toBeInTheDocument();
    const recalculateButton = screen.getByRole('button', { name: 'Recalculate all' });
    expect(recalculateButton).toBeEnabled();

    await user.click(recalculateButton);

    await waitFor(() => {
      expect(mocks.recalculateMock).toHaveBeenCalled();
    });
  });

  it('renders the identity risk profile breakdown', async () => {
    mocks.profileMock.mockResolvedValue(profilePayload);

    renderPage(<IdentityRiskProfilePage />);

    expect(await screen.findByText(/84/)).toBeInTheDocument();
    expect(screen.getByText('High')).toBeInTheDocument();
    expect(screen.getByText('Repeated authentication failures')).toBeInTheDocument();
  });

  it('labels statistical findings and reconstructed investigation evidence', async () => {
    mocks.investigationMock.mockResolvedValue(investigationPayload);

    renderPage(<IdentityInvestigationPage />);

    expect(await screen.findByText('statistical')).toBeInTheDocument();
    expect(
      screen.getByText(/reconstructed investigation sequence, not proven attack chain/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText('KS-COR-001').length).toBeGreaterThan(0);
  });
});
