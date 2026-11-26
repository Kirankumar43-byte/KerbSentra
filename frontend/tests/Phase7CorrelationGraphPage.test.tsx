import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CorrelationGraphPage } from '@/features/identity/CorrelationGraphPage';

const mocks = vi.hoisted(() => ({
  permissions: ['graph.read', 'analytics.replay'],
  graphMock: vi.fn(),
  replayMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: mocks.permissions },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    correlationGraph: mocks.graphMock,
    replayCorrelations: mocks.replayMock,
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

const graphPayload = {
  nodes: [
    {
      id: 'identity-1',
      type: 'identity',
      label: 'Fixture Analyst',
      risk_category: 'High',
      data_class: 'synthetic_fixture',
      details: {},
    },
    {
      id: 'asset-1',
      type: 'asset',
      label: 'WS-01',
      data_class: 'synthetic_fixture',
      details: {},
    },
  ],
  edges: [
    {
      id: 'edge-1',
      source: 'identity-1',
      target: 'asset-1',
      label: 'KS-COR-001',
      basis: 'observed',
      strength: 'high',
      rule_id: 'KS-COR-001',
      correlation_id: 'correlation-1',
      evidence_count: 2,
      window_start: '2026-11-25T09:00:00Z',
      window_end: '2026-11-25T10:00:00Z',
    },
  ],
  limitations: ['Edges express stored correlation evidence, not exploitation.'],
};

const replayResult = {
  action: 'correlation_replay',
  scope: 'all',
  identities_processed: 0,
  records_created: 1,
  limitations: [],
};

describe('Phase 7 correlation graph page', () => {
  afterEach(() => {
    mocks.permissions = ['graph.read', 'analytics.replay'];
    mocks.graphMock.mockReset();
    mocks.replayMock.mockReset();
  });

  it('renders observed edges and replays correlations', async () => {
    mocks.graphMock.mockResolvedValue(graphPayload);
    mocks.replayMock.mockResolvedValue(replayResult);
    const user = userEvent.setup();

    renderPage(<CorrelationGraphPage />);

    const graph = await screen.findByLabelText('Correlation graph');
    expect(graph.tagName.toLowerCase()).toBe('svg');
    expect(screen.getAllByText('KS-COR-001').length).toBeGreaterThan(0);

    await user.click(screen.getByRole('button', { name: 'Replay correlations' }));

    await waitFor(() => {
      expect(mocks.replayMock).toHaveBeenCalled();
    });
  });

  it('shows an unavailable state without graph.read permission', async () => {
    mocks.permissions = [];

    renderPage(<CorrelationGraphPage />);

    expect(await screen.findByText('Graph unavailable')).toBeInTheDocument();
    expect(mocks.graphMock).not.toHaveBeenCalled();
  });
});
