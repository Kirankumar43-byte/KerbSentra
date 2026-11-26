import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { SystemHealthPage } from '@/features/health/SystemHealthPage';
import { ResponsePage } from '@/features/incidents/ResponsePage';

const mocks = vi.hoisted(() => ({
  playbooks: vi.fn(),
  responseRequests: vi.fn(),
  executeResponse: vi.fn(),
  health: vi.fn(),
  ready: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['response.read', 'response.execute'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    playbooks: mocks.playbooks,
    responseRequests: mocks.responseRequests,
    executeResponse: mocks.executeResponse,
    health: mocks.health,
    ready: mocks.ready,
  },
}));

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

describe('Phase 11 labeling', () => {
  it('labels simulated response output as diagnostic rather than remediation', async () => {
    const user = userEvent.setup();
    mocks.playbooks.mockResolvedValue({ items: [], limitations: [] });
    mocks.responseRequests.mockResolvedValue({
      items: [
        {
          id: 'approval-1',
          incident_id: 'incident-1',
          playbook_id: 'playbook-1',
          requested_by: null,
          approved_by: null,
          target_type: 'identity',
          target_identifier: 'analyst',
          environment_name: 'local-simulation',
          status: 'approved',
          reason: 'Synthetic exercise',
          decided_at: null,
          expires_at: '2026-11-26T12:00:00Z',
          consumed_at: null,
          created_at: '2026-11-26T10:00:00Z',
          limitations: [],
        },
      ],
      next_cursor: null,
      limitations: [],
    });
    mocks.executeResponse.mockResolvedValue({
      id: 'execution-1',
      approval_id: 'approval-1',
      incident_id: 'incident-1',
      playbook_id: 'playbook-1',
      mode: 'simulation',
      status: 'succeeded',
      started_at: '2026-11-26T10:00:00Z',
      finished_at: null,
      result: { simulated: true },
      rollback_detail: null,
      actor_user_id: null,
      created_at: '2026-11-26T10:00:00Z',
      limitations: [],
    });

    renderPage(<ResponsePage />);

    await user.click(await screen.findByRole('button', { name: 'Execute simulation' }));

    const result = await screen.findByText(
      /Diagnostic simulation result \(not proof of remediation\)/,
    );
    expect(result).toBeInTheDocument();
    expect(result).toHaveTextContent('"simulated":true');
    await waitFor(() => expect(mocks.executeResponse).toHaveBeenCalledTimes(1));
  });

  it('does not expose a raw readiness link on system health', async () => {
    mocks.health.mockResolvedValue({
      status: 'ok',
      service: 'kerbsentra-api',
      version: '0.3.0',
    });
    mocks.ready.mockResolvedValue({
      status: 'ready',
      checks: { database: 'ok' },
    });

    const { container } = renderPage(<SystemHealthPage />);

    expect(await screen.findByText('ready')).toBeInTheDocument();
    expect(container.querySelector('a[href*="/api/v1/ready"]')).toBeNull();
  });
});
