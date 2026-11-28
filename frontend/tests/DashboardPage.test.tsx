import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { DashboardPage } from '@/features/dashboard/DashboardPage';

const { usersMock, sessionsMock, auditMock, healthMock, readyMock } = vi.hoisted(() => ({
  usersMock: vi.fn(),
  sessionsMock: vi.fn(),
  auditMock: vi.fn(),
  healthMock: vi.fn(),
  readyMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: {
      id: 'user-1',
      email: 'analyst@lab.local',
      display_name: 'Analyst',
      mfa_enabled: true,
      roles: ['analyst'],
      permissions: ['users.read'],
    },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    users: usersMock,
    sessions: sessionsMock,
    audit: auditMock,
    health: healthMock,
    ready: readyMock,
  },
}));

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <DashboardPage />
    </QueryClientProvider>,
  );
}

describe('DashboardPage', () => {
  afterEach(() => {
    usersMock.mockReset();
    sessionsMock.mockReset();
    auditMock.mockReset();
    healthMock.mockReset();
    readyMock.mockReset();
  });

  it('shows an API error without inventing metrics', async () => {
    usersMock.mockRejectedValue(new Error('users.read permission denied'));
    sessionsMock.mockResolvedValue([]);
    auditMock.mockResolvedValue([]);
    healthMock.mockResolvedValue({ status: 'ok', service: 'kerbsentra', version: 'test' });
    readyMock.mockResolvedValue({ status: 'ready', checks: {} });

    renderDashboard();

    expect(await screen.findByText('users.read permission denied')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
    expect(screen.queryByText('12 alerts')).not.toBeInTheDocument();
  });
});
