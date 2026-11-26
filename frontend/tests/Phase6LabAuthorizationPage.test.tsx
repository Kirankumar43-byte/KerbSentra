import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LabAuthorizationPage } from '@/features/integrations/LabAuthorizationPage';
import type { LabAuthorizationPayload, LabAuthorizationView } from '@/types/api';

const mocks = vi.hoisted(() => ({
  statusMock: vi.fn(),
  authorizationsMock: vi.fn(),
  createMock:
    vi.fn<(tokens: unknown, payload: LabAuthorizationPayload) => Promise<LabAuthorizationView>>(),
  revokeMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['integrations.read', 'lab.authorize'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    labStatus: mocks.statusMock,
    labAuthorizations: mocks.authorizationsMock,
    createLabAuthorization: mocks.createMock,
    revokeLabAuthorization: mocks.revokeMock,
  },
}));

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

const authorization: LabAuthorizationView = {
  id: 'authorization-1',
  lab_name: 'Isolated AD Lab',
  status: 'active',
  scope: { domains: ['lab.example'], hosts: ['LAB-WIN-01'], source_types: ['wazuh'] },
  authorized_by: 'Lab owner',
  approved_by_user_id: null,
  starts_at: '2026-11-25T10:00:00Z',
  expires_at: '2026-11-25T11:00:00Z',
  revoked_at: null,
  notes: null,
  created_at: '2026-11-25T10:00:00Z',
  is_current: true,
};

describe('LabAuthorizationPage', () => {
  afterEach(() => {
    mocks.statusMock.mockReset();
    mocks.authorizationsMock.mockReset();
    mocks.createMock.mockReset();
    mocks.revokeMock.mockReset();
  });

  it('shows authorization status, creates, and revokes through the API', async () => {
    mocks.statusMock.mockResolvedValue({
      current_authorization: authorization,
      lab_live_ingestion_allowed: true,
      limitations: ['Authorization does not prove lab connectivity.'],
    });
    mocks.authorizationsMock.mockResolvedValue({ items: [authorization] });
    mocks.createMock.mockResolvedValue(authorization);
    mocks.revokeMock.mockResolvedValue({ ...authorization, status: 'revoked', is_current: false });
    const user = userEvent.setup();

    renderPage(<LabAuthorizationPage />);

    expect(await screen.findByText('Lab-live allowed')).toBeInTheDocument();
    expect(screen.getByText('Authorization does not prove lab connectivity.')).toBeInTheDocument();
    expect(screen.getByText('Isolated AD Lab')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Lab name'), 'Isolated AD Lab');
    await user.type(screen.getByLabelText('Authorized by'), 'Lab owner');
    await user.type(screen.getByLabelText('Hosts (comma separated)'), 'LAB-WIN-01, LAB-DC-01');
    await user.click(screen.getByRole('button', { name: 'Create authorization' }));

    await waitFor(() => {
      expect(mocks.createMock).toHaveBeenCalled();
    });
    const payload = mocks.createMock.mock.calls[0]?.[1];
    expect(payload?.scope.hosts).toEqual(['LAB-WIN-01', 'LAB-DC-01']);
    expect(payload?.scope.source_types).toEqual(['wazuh']);

    await user.click(screen.getAllByRole('button', { name: 'Revoke' })[0]);
    await waitFor(() => {
      expect(mocks.revokeMock).toHaveBeenCalledWith(
        { accessToken: 'access-token', csrfToken: 'csrf-token' },
        'authorization-1',
      );
    });
  });
});
