import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { ThreatIntelPage } from '@/features/intel/ThreatIntelPage';

const mocks = vi.hoisted(() => ({
  intelStatus: vi.fn(),
  intelIndicators: vi.fn(),
  intelIndicatorDetail: vi.fn(),
  enrichIndicator: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['intel.read', 'intel.write'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    intelStatus: mocks.intelStatus,
    intelIndicators: mocks.intelIndicators,
    intelIndicatorDetail: mocks.intelIndicatorDetail,
    enrichIndicator: mocks.enrichIndicator,
  },
}));

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

const indicator = {
  id: 'indicator-1',
  indicator_type: 'ip',
  value: '198.51.100.10',
  first_seen_at: '2026-11-26T10:00:00Z',
  data_class: 'synthetic_fixture',
};

const enrichment = {
  id: 'enrichment-1',
  indicator_id: indicator.id,
  provider: 'fixture',
  provider_ref: 'fixture-ip-1',
  fetched_at: '2026-11-26T10:00:00Z',
  expires_at: '2026-11-26T11:00:00Z',
  confidence: 0.86,
  attribution: 'synthetic-fixture-actor',
  reputation: 'suspicious',
  status: 'active',
};

describe('Threat intelligence page', () => {
  it('shows no-provider empty state and disables enrichment', async () => {
    mocks.intelStatus.mockResolvedValue({
      provider: '',
      configured: false,
      provider_state: 'not_configured',
      cache_ttl_seconds: 300,
      max_indicators: 50,
      limitations: ['No provider is configured.'],
    });
    mocks.intelIndicators.mockResolvedValue({ items: [], next_cursor: null, limitations: [] });
    mocks.intelIndicatorDetail.mockResolvedValue({
      indicator,
      enrichments: [],
      limitations: [],
    });

    renderPage(<ThreatIntelPage />);

    expect(await screen.findByText('No provider configured')).toBeInTheDocument();
    expect(screen.getByText('Untrusted provider attribution')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Enrich indicator' })).toBeDisabled();
    expect(mocks.enrichIndicator).not.toHaveBeenCalled();
  });

  it('enriches a validated indicator and shows stored reputation without provider body', async () => {
    const user = userEvent.setup();
    mocks.intelStatus.mockResolvedValue({
      provider: 'fixture',
      configured: true,
      provider_state: 'fixture',
      cache_ttl_seconds: 300,
      max_indicators: 50,
      limitations: [],
    });
    mocks.intelIndicators.mockResolvedValue({
      items: [indicator],
      next_cursor: null,
      limitations: [],
    });
    mocks.intelIndicatorDetail.mockResolvedValue({
      indicator,
      enrichments: [enrichment],
      limitations: [],
    });
    mocks.enrichIndicator.mockResolvedValue({
      indicator,
      enrichments: [enrichment],
      status: 'ok',
      limitations: ['Fixture provider uses synthetic data.'],
    });

    renderPage(<ThreatIntelPage />);

    await user.type(screen.getByLabelText('Indicator value'), indicator.value);
    await user.click(screen.getByRole('button', { name: 'Enrich indicator' }));

    await waitFor(() =>
      expect(mocks.enrichIndicator).toHaveBeenCalledWith(
        expect.objectContaining({ accessToken: 'access-token' }),
        { indicator_type: 'ip', value: indicator.value },
      ),
    );
    expect(await screen.findByText('Reputation: suspicious')).toBeInTheDocument();
    expect(screen.getByText('Confidence 86%')).toBeInTheDocument();
    expect(screen.getByText('Untrusted provider attribution')).toBeInTheDocument();
    expect(screen.queryByText('provider_ref')).not.toBeInTheDocument();
  });
});
