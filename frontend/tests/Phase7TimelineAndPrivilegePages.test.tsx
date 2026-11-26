import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AttackTimelinePage } from '@/features/identity/AttackTimelinePage';
import { PrivilegedIdentityExposurePage } from '@/features/identity/PrivilegedIdentityExposurePage';

const mocks = vi.hoisted(() => ({
  overviewMock: vi.fn(),
  profileMock: vi.fn(),
  investigationMock: vi.fn(),
  graphMock: vi.fn(),
  replayMock: vi.fn(),
  timelineMock: vi.fn(),
  privilegeMock: vi.fn(),
  recalculateMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['events.read', 'identities.read'] },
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

const timelinePayload = {
  items: [
    {
      method_version: '1.0.0',
      source_event_id: 'event-1',
      event_id: 'event-1',
      occurred_at: '2026-11-25T10:00:00Z',
      display_occurred_at: '2026-11-25T10:00:00Z',
      display_timezone: 'UTC',
      alert_ids: ['alert-1'],
      identity_id: 'identity-1',
      identity_name: 'Fixture Analyst',
      asset_id: 'asset-1',
      asset_name: 'WS-01',
      event_source: 'windows_event_log',
      event_code: '4625',
      action: 'logon_failure',
      outcome: 'failure',
      severity: 'high',
      detection_reference: 'KS-RULE-001',
      correlation_ids: ['correlation-1'],
      evidence_summary: 'Failed logon observed from 10.10.10.10',
      timestamp_reliability: 'reliable',
      clock_skew_seconds: null,
      data_class: 'synthetic_fixture',
    },
  ],
  next_cursor: null,
  limitations: ['Fixture timeline entries are stored evidence summaries.'],
  reconstructed_sequence_not_proven_attack_chain: true,
};

const privilegePayload = {
  items: [
    {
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
    },
  ],
  next_cursor: null,
  limitations: ['Privilege status is evidence-based.'],
};

describe('Phase 7 timeline and privilege pages', () => {
  afterEach(() => {
    mocks.overviewMock.mockReset();
    mocks.profileMock.mockReset();
    mocks.investigationMock.mockReset();
    mocks.graphMock.mockReset();
    mocks.replayMock.mockReset();
    mocks.timelineMock.mockReset();
    mocks.privilegeMock.mockReset();
    mocks.recalculateMock.mockReset();
  });

  it('renders reconstructed timeline entries with event codes', async () => {
    mocks.timelineMock.mockResolvedValue(timelinePayload);

    renderPage(<AttackTimelinePage />);

    expect(await screen.findByText(/not proven attack chain/i)).toBeInTheDocument();
    expect((await screen.findAllByText('4625')).length).toBeGreaterThan(0);

    await waitFor(() => {
      expect(mocks.timelineMock).toHaveBeenCalled();
    });
  });

  it('renders verified privileged identity exposure', async () => {
    mocks.privilegeMock.mockResolvedValue(privilegePayload);

    renderPage(<PrivilegedIdentityExposurePage />);

    expect(await screen.findByText('Fixture Analyst')).toBeInTheDocument();
    expect(screen.getAllByText('verified').length).toBeGreaterThan(0);

    await waitFor(() => {
      expect(mocks.privilegeMock).toHaveBeenCalled();
    });
  });
});
