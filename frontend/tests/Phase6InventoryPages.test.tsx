import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AssetInventoryPage } from '@/features/integrations/AssetInventoryPage';
import { IdentityInventoryPage } from '@/features/integrations/IdentityInventoryPage';
import { WindowsEndpointsPage } from '@/features/integrations/WindowsEndpointsPage';

const mocks = vi.hoisted(() => ({
  identitiesMock: vi.fn(),
  assetsMock: vi.fn(),
  endpointsMock: vi.fn(),
}));

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    status: 'authenticated',
    user: { permissions: ['identities.read', 'assets.read'] },
    tokens: { accessToken: 'access-token', csrfToken: 'csrf-token' },
    login: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
  }),
}));

vi.mock('@/services/api', () => ({
  api: {
    identities: mocks.identitiesMock,
    assets: mocks.assetsMock,
    windowsEndpoints: mocks.endpointsMock,
  },
}));

function renderPage(page: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchInterval: false } },
  });
  return render(<QueryClientProvider client={queryClient}>{page}</QueryClientProvider>);
}

describe('Phase 6 inventory pages', () => {
  afterEach(() => {
    mocks.identitiesMock.mockReset();
    mocks.assetsMock.mockReset();
    mocks.endpointsMock.mockReset();
  });

  it('renders identities from the API', async () => {
    mocks.identitiesMock.mockResolvedValue({
      items: [
        {
          id: 'identity-1',
          source: 'active_directory',
          kind: 'privileged_user',
          object_guid: 'guid-1',
          normalized_name: 'LAB\\admin',
          sam_account_name: 'admin',
          user_principal_name: 'admin@lab.example',
          sid: 'S-1-5-21-1',
          display_name: 'Lab Administrator',
          email: 'admin@lab.example',
          enabled: true,
          privilege_tier: 'tier0',
          last_logon_at: null,
          password_last_set_at: null,
          when_created: null,
          data_class: 'synthetic_fixture',
          directory_synced: true,
          last_seen_at: null,
          observation_count: 0,
        },
      ],
      next_cursor: null,
    });

    renderPage(<IdentityInventoryPage />);

    expect(await screen.findByText('LAB\\admin')).toBeInTheDocument();
    expect(screen.getByText('privileged_user')).toBeInTheDocument();
    expect(mocks.identitiesMock).toHaveBeenCalled();
  });

  it('renders assets from the API', async () => {
    mocks.assetsMock.mockResolvedValue({
      items: [
        {
          id: 'asset-1',
          source: 'active_directory',
          asset_type: 'domain_controller',
          object_guid: 'guid-asset-1',
          normalized_name: 'LAB-DC-01',
          hostname: 'LAB-DC-01',
          fqdn: 'lab-dc-01.lab.example',
          ip_addresses: ['10.20.30.10'],
          operating_system: 'Windows Server',
          domain: 'lab.example',
          criticality: 'high',
          data_class: 'synthetic_fixture',
          directory_synced: true,
          last_seen_at: null,
          observation_count: 0,
        },
      ],
      next_cursor: null,
    });

    renderPage(<AssetInventoryPage />);

    expect(await screen.findByText('LAB-DC-01')).toBeInTheDocument();
    expect(screen.getByText('10.20.30.10')).toBeInTheDocument();
    expect(mocks.assetsMock).toHaveBeenCalled();
  });

  it('renders Windows endpoints and limitations from the API', async () => {
    mocks.endpointsMock.mockResolvedValue({
      items: [
        {
          asset_id: 'asset-2',
          hostname: 'LAB-WIN-01',
          source: 'active_directory',
          data_class: 'synthetic_fixture',
          last_event_at: null,
          event_count: 0,
          telemetry_status: null,
        },
      ],
      limitations: ['No agent liveness is claimed without an authorized live lab.'],
    });

    renderPage(<WindowsEndpointsPage />);

    expect(await screen.findByText('LAB-WIN-01')).toBeInTheDocument();
    expect(screen.getByText('No health data')).toBeInTheDocument();
    expect(
      screen.getByText('No agent liveness is claimed without an authorized live lab.'),
    ).toBeInTheDocument();
  });
});
