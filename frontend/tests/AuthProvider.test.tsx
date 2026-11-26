import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi, type Mock } from 'vitest';

import { AuthProvider } from '@/features/auth/AuthProvider';
import { useAuth } from '@/hooks/useAuth';
import { ApiError, type ApiAuthHandlers } from '@/services/api';

const { refreshMock, setApiAuthHandlersMock } = vi.hoisted(() => ({
  refreshMock: vi.fn() as Mock,
  setApiAuthHandlersMock: vi.fn<(handlers: ApiAuthHandlers | null) => void>(),
}));

vi.mock('@/services/api', async (importOriginal) => {
  const actual = await importOriginal<{ api: Record<string, unknown> }>();
  return {
    ...actual,
    api: {
      ...actual.api,
      refresh: refreshMock,
    },
    setApiAuthHandlers: setApiAuthHandlersMock,
  };
});

function latestAuthHandlers(): ApiAuthHandlers {
  const call = setApiAuthHandlersMock.mock.calls.at(-1);
  if (!call) {
    throw new Error('API auth handlers were not registered');
  }
  const handlers = call[0];
  if (!handlers) {
    throw new Error('API auth handlers were cleared');
  }
  return handlers;
}

function SessionProbe() {
  const { status, tokens, denial } = useAuth();
  return (
    <div>
      <span data-testid="status">{status}</span>
      <span data-testid="tokens">{tokens.accessToken ? 'memory' : 'none'}</span>
      <span data-testid="denial">{denial ? `${denial.code}: ${denial.message}` : 'none'}</span>
    </div>
  );
}

function renderProvider() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <SessionProbe />
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe('AuthProvider session handling', () => {
  afterEach(() => {
    document.cookie = 'kerbsentra_csrf=; Path=/; Max-Age=0; SameSite=Strict';
    window.localStorage.clear();
    window.sessionStorage.clear();
    refreshMock.mockReset();
    setApiAuthHandlersMock.mockReset();
  });

  it('restores a session from the CSRF cookie without using browser token storage', async () => {
    document.cookie = 'kerbsentra_csrf=csrf-from-cookie; Path=/; Max-Age=60; SameSite=Strict';
    refreshMock.mockResolvedValue({
      access_token: 'memory-access-token',
      token_type: 'bearer',
      expires_in: 3600,
      csrf_token: 'rotated-csrf-token',
      user: {
        id: 'user-1',
        email: 'analyst@lab.local',
        display_name: 'Analyst',
        mfa_enabled: true,
        roles: ['analyst'],
        permissions: ['users.read'],
      },
    });

    renderProvider();

    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('authenticated');
    });
    expect(screen.getByTestId('tokens')).toHaveTextContent('memory');
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    expect(document.cookie).toContain('kerbsentra_csrf=rotated-csrf-token');
    expect(document.cookie).not.toContain('memory-access-token');
  });

  it('becomes unauthenticated when no refresh cookie is present', async () => {
    renderProvider();
    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('unauthenticated');
    });
    expect(refreshMock).not.toHaveBeenCalled();
  });

  it('refreshes on a 401 from a safe read and reuses in-memory tokens', async () => {
    document.cookie = 'kerbsentra_csrf=csrf-from-cookie; Path=/; Max-Age=60; SameSite=Strict';
    refreshMock.mockResolvedValue({
      access_token: 'memory-access-token',
      token_type: 'bearer',
      expires_in: 3600,
      csrf_token: 'rotated-csrf-token',
      user: {
        id: 'user-1',
        email: 'analyst@lab.local',
        display_name: 'Analyst',
        mfa_enabled: true,
        mfa_required: false,
        roles: ['analyst'],
        permissions: ['users.read'],
      },
    });

    renderProvider();
    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('authenticated');
    });

    const handlers = latestAuthHandlers();
    let refreshed: unknown;
    await act(async () => {
      refreshed = await handlers.onUnauthorized(
        new ApiError(401, 'auth.token_expired', 'Expired'),
        { method: 'GET', path: '/api/v1/admin/users' },
      );
    });

    expect(refreshed).toMatchObject({
      accessToken: 'memory-access-token',
      csrfToken: 'rotated-csrf-token',
    });
    expect(screen.getByTestId('tokens')).toHaveTextContent('memory');
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it('clears the session on a 401 from an unsafe mutation', async () => {
    document.cookie = 'kerbsentra_csrf=csrf-from-cookie; Path=/; Max-Age=60; SameSite=Strict';
    refreshMock.mockResolvedValue({
      access_token: 'memory-access-token',
      token_type: 'bearer',
      expires_in: 3600,
      csrf_token: 'rotated-csrf-token',
      user: {
        id: 'user-1',
        email: 'analyst@lab.local',
        display_name: 'Analyst',
        mfa_enabled: true,
        mfa_required: false,
        roles: ['analyst'],
        permissions: ['users.read'],
      },
    });

    renderProvider();
    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('authenticated');
    });

    const handlers = latestAuthHandlers();
    let refreshed: unknown;
    await act(async () => {
      refreshed = await handlers.onUnauthorized(
        new ApiError(401, 'auth.token_expired', 'Expired'),
        { method: 'POST', path: '/api/v1/alerts/alert-1/notes' },
      );
    });

    expect(refreshed).toBeNull();
    expect(screen.getByTestId('status')).toHaveTextContent('unauthenticated');
    expect(screen.getByTestId('tokens')).toHaveTextContent('none');
    expect(document.cookie).not.toContain('kerbsentra_csrf=csrf-from-cookie');
  });

  it('renders a stable denied state for a 403 from the API', async () => {
    renderProvider();
    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('unauthenticated');
    });

    const handlers = latestAuthHandlers();
    act(() => {
      handlers.onForbidden(
        new ApiError(403, 'authz.object_denied', 'That incident is outside your scope.'),
        { method: 'GET', path: '/api/v1/incidents/incident-1' },
      );
    });

    await waitFor(() => {
      expect(screen.getByTestId('denial')).toHaveTextContent(
        'authz.object_denied: You do not have access to this resource.',
      );
    });
    expect(screen.getByTestId('denial')).not.toHaveTextContent(
      'That incident is outside your scope.',
    );
  });
});
