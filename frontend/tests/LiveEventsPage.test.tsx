import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LiveEventsPage } from '@/features/events/LiveEventsPage';

type EventsQuery = { sourceName?: string; eventCode?: string; cursor?: string | null };

const { eventsMock } = vi.hoisted(() => ({
  eventsMock: vi.fn<(tokens: unknown, query?: EventsQuery) => Promise<unknown>>(),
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
  api: { events: eventsMock },
}));

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <LiveEventsPage />
    </QueryClientProvider>,
  );
}

describe('LiveEventsPage', () => {
  afterEach(() => {
    eventsMock.mockReset();
  });

  it('renders only events returned by the API', async () => {
    eventsMock.mockResolvedValue({
      items: [
        {
          id: 'event-1',
          raw_event_id: 'raw-1',
          event_source_id: 'source-1',
          source_name: 'LAB-WIN-01',
          source_type: 'windows_event_log',
          data_class: 'synthetic_fixture',
          occurred_at: '2026-11-25T10:00:00Z',
          ingested_at: '2026-11-25T10:00:01Z',
          clock_skew_seconds: -1.5,
          provider: 'security',
          event_code: '4624',
          action: 'logon',
          outcome: 'success',
          identity_name: 'LAB\\Administrator',
          target_identity_name: null,
          asset_name: 'LAB-WIN-01',
          source_ip: '192.0.2.10',
          session_ref: '0x2a7f1',
          mitre_technique: null,
          attributes: {},
        },
      ],
      next_cursor: null,
    });

    renderPage();

    expect((await screen.findAllByText('LAB-WIN-01')).length).toBeGreaterThan(0);
    expect(screen.getByText('logon')).toBeInTheDocument();
    expect(screen.getByText('4624')).toBeInTheDocument();
    expect(screen.getByText('192.0.2.10')).toBeInTheDocument();
    expect(screen.queryByText('No events returned')).not.toBeInTheDocument();
  });

  it('applies filters and follows the API pagination cursor', async () => {
    const user = userEvent.setup();
    eventsMock.mockResolvedValue({ items: [], next_cursor: null });

    renderPage();

    await user.type(screen.getByLabelText('Source name'), 'LAB-WIN-02');
    await user.type(screen.getByLabelText('Event code'), '1');
    await user.click(screen.getByRole('button', { name: 'Apply' }));

    await waitFor(() => {
      expect(
        eventsMock.mock.calls.some(
          ([, query]) => query?.sourceName === 'LAB-WIN-02' && query?.eventCode === '1',
        ),
      ).toBe(true);
    });

    eventsMock.mockResolvedValue({ items: [], next_cursor: 'next-page' });
    await user.click(screen.getByRole('button', { name: 'Refresh' }));

    expect(await screen.findByRole('button', { name: 'Load more' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Load more' }));

    await waitFor(() => {
      expect(eventsMock.mock.calls.some(([, query]) => query?.cursor === 'next-page')).toBe(true);
    });
  });
});
