import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TelemetryHealthPage } from '@/features/telemetry/TelemetryHealthPage';

const { healthMock, gapsMock } = vi.hoisted(() => ({
  healthMock: vi.fn(),
  gapsMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: null,
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    telemetryHealth: healthMock,
    telemetryGaps: gapsMock,
  },
}));

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <TelemetryHealthPage />
    </QueryClientProvider>,
  );
}

describe('TelemetryHealthPage', () => {
  afterEach(() => {
    healthMock.mockReset();
    gapsMock.mockReset();
  });

  it('shows health and gaps returned by the telemetry API', async () => {
    healthMock.mockResolvedValue({
      sources: [
        {
          id: 'health-1',
          event_source_id: 'source-1',
          source_name: 'LAB-WIN-02',
          source_type: 'sysmon',
          data_class: 'synthetic_fixture',
          checked_at: '2026-11-25T11:00:00Z',
          status: 'active',
          last_event_at: '2026-11-25T10:59:00Z',
          lag_seconds: 60,
          clock_skew_seconds: -1.25,
          events_received: 1,
          detail: { accepted: 1, duplicate: 0, malformed: 0 },
        },
      ],
      search: {
        status: 'disabled',
        detail: 'Search is served from PostgreSQL.',
      },
      limitations: ['Telemetry health does not prove agent liveness.'],
    });
    gapsMock.mockResolvedValue({
      gaps: [
        {
          gap_type: 'no_source_configured',
          source_name: null,
          source_type: 'wazuh',
          detail: 'No source of this type has submitted an authenticated batch.',
          observed_at: null,
        },
      ],
      limitations: ['Detection coverage is evaluated by the Phase 5 rules engine.'],
    });

    renderPage();

    expect(await screen.findByText('LAB-WIN-02')).toBeInTheDocument();
    expect(screen.getByText('OpenSearch disabled')).toBeInTheDocument();
    expect(screen.getByText('no_source_configured')).toBeInTheDocument();
    expect(screen.getByText('Telemetry health does not prove agent liveness.')).toBeInTheDocument();
    expect(
      screen.getByText('Detection coverage is evaluated by the Phase 5 rules engine.'),
    ).toBeInTheDocument();
  });
});
