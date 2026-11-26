import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { DirectorySyncPage } from '@/features/integrations/DirectorySyncPage';
import { IntegrationsPage } from '@/features/integrations/IntegrationsPage';

const mocks = vi.hoisted(() => ({
  statusMock: vi.fn(),
  validateMock: vi.fn(),
  syncMock: vi.fn(),
  ingestMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: {
      permissions: ['integrations.read', 'integrations.write', 'integrations.sync'],
    },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    integrationStatuses: mocks.statusMock,
    validateIntegration: mocks.validateMock,
    syncIntegration: mocks.syncMock,
    ingestWazuhFixture: mocks.ingestMock,
  },
}));

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

const statusPayload = {
  items: [
    {
      id: 'status-wazuh',
      name: 'Wazuh Connector',
      kind: 'wazuh',
      mode: 'fixture',
      status: 'fixture',
      endpoint: null,
      secret_ref: 'WAZUH_API_PASSWORD',
      api_version: null,
      validation_status: 'fixture_valid',
      last_validated_at: '2026-11-25T10:00:00Z',
      last_sync_at: '2026-11-25T10:05:00Z',
      last_success_at: '2026-11-25T10:05:00Z',
      last_error_at: null,
      last_error_code: null,
      last_error_detail: null,
      counts: { alerts: 3 },
      detail: {},
    },
    {
      id: 'status-directory',
      name: 'Directory Connector',
      kind: 'directory',
      mode: 'fixture',
      status: 'fixture',
      endpoint: null,
      secret_ref: 'DIRECTORY_BIND_PASSWORD',
      api_version: null,
      validation_status: 'fixture_valid',
      last_validated_at: '2026-11-25T10:00:00Z',
      last_sync_at: null,
      last_success_at: null,
      last_error_at: null,
      last_error_code: null,
      last_error_detail: null,
      counts: {},
      detail: {},
    },
  ],
  limitations: ['Fixture data does not prove agent liveness.'],
};

describe('Phase 6 integration pages', () => {
  afterEach(() => {
    mocks.statusMock.mockReset();
    mocks.validateMock.mockReset();
    mocks.syncMock.mockReset();
    mocks.ingestMock.mockReset();
  });

  it('renders backend status and runs integration actions', async () => {
    mocks.statusMock.mockResolvedValue(statusPayload);
    mocks.validateMock.mockResolvedValue({
      kind: 'wazuh',
      mode: 'fixture',
      status: 'fixture',
      detail: {},
      counts: {},
    });
    mocks.syncMock.mockResolvedValue({
      kind: 'directory',
      mode: 'fixture',
      status: 'fixture',
      detail: {},
      counts: { identities_created: 3, assets_created: 2 },
    });
    mocks.ingestMock.mockResolvedValue({
      source_id: 'source-1',
      source_name: 'fixture-wazuh-lab',
      source_type: 'wazuh',
      data_class: 'synthetic_fixture',
      received: 3,
      accepted: 3,
      duplicate: 0,
      malformed: 0,
      limitations: [],
    });
    const user = userEvent.setup();

    renderPage(<IntegrationsPage />);

    expect(await screen.findByText('Wazuh Connector')).toBeInTheDocument();
    expect(screen.getByText('Fixture data does not prove agent liveness.')).toBeInTheDocument();

    await user.click(screen.getAllByRole('button', { name: 'Validate' })[0]);
    await waitFor(() => {
      expect(mocks.validateMock).toHaveBeenCalledWith(
        { accessToken: 'access-token', csrfToken: 'csrf-token' },
        { kind: 'wazuh' },
      );
    });

    await user.click(screen.getAllByRole('button', { name: 'Sync' })[0]);
    await waitFor(() => {
      expect(mocks.syncMock).toHaveBeenCalled();
    });

    await user.click(screen.getByRole('button', { name: 'Ingest synthetic fixture' }));
    await waitFor(() => {
      expect(mocks.ingestMock).toHaveBeenCalledWith(
        { accessToken: 'access-token', csrfToken: 'csrf-token' },
        { source_name: 'fixture-wazuh-lab' },
      );
    });
  });

  it('syncs the directory connector through the API', async () => {
    mocks.statusMock.mockResolvedValue(statusPayload);
    mocks.syncMock.mockResolvedValue({
      kind: 'directory',
      mode: 'fixture',
      status: 'fixture',
      detail: {},
      counts: {
        identities_created: 3,
        assets_created: 2,
        identities_updated: 0,
        assets_updated: 0,
      },
    });
    const user = userEvent.setup();

    renderPage(<DirectorySyncPage />);

    expect(await screen.findByText('Directory connector')).toBeInTheDocument();
    await user.click(await screen.findByRole('button', { name: 'Sync directory fixture' }));
    await waitFor(() => {
      expect(mocks.syncMock).toHaveBeenCalledWith(
        { accessToken: 'access-token', csrfToken: 'csrf-token' },
        { kind: 'directory' },
      );
    });
    expect(await screen.findByText(/Created 3 identities and 2 assets/)).toBeInTheDocument();
  });
});
