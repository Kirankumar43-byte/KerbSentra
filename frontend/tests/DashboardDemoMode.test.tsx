import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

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
    user: { id: 'user-1', email: 'analyst@lab.local', display_name: 'Analyst' },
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

vi.mock('@/features/demo/demoModeContext', () => ({
  useDemoMode: () => ({ enabled: true, setEnabled: vi.fn() }),
}));

function renderDashboard() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <DashboardPage />
    </QueryClientProvider>,
  );
}

describe('DashboardPage demo mode', () => {
  it('renders synthetic console data without reading operator records', () => {
    healthMock.mockResolvedValue({ status: 'ok', service: 'kerbsentra', version: 'test' });
    readyMock.mockResolvedValue({ status: 'ready', checks: {} });

    renderDashboard();

    expect(screen.getByText('Synthetic threat snapshot')).toBeInTheDocument();
    expect(screen.getAllByText(/DEMO DATA/i).length).toBeGreaterThan(0);
    expect(screen.getByRole('table', { name: 'Synthetic security events' })).toBeInTheDocument();
    expect(usersMock).not.toHaveBeenCalled();
    expect(sessionsMock).not.toHaveBeenCalled();
    expect(auditMock).not.toHaveBeenCalled();
  });
});
