import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { api, ApiError, setApiAuthHandlers } from '@/services/api';

const fetchMock = vi.fn();

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers(headers),
    json: vi.fn().mockResolvedValue(body),
  } as unknown as Response;
}

const adminUser = {
  id: 'user-1',
  email: 'analyst@lab.local',
  display_name: 'Analyst',
  mfa_enabled: true,
  disabled_at: null,
  created_at: '2026-11-25T00:00:00Z',
  updated_at: '2026-11-25T00:00:00Z',
  roles: ['admin'],
};

describe('typed API client', () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    setApiAuthHandlers(null);
    vi.unstubAllGlobals();
  });

  it('surfaces API errors without exposing token material', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(
        {
          error: {
            code: 'invalid_credentials',
            message: 'Invalid email or password',
            request_id: 'req-123',
          },
        },
        401,
      ),
    );

    await expect(api.login({ email: 'a@b.local', password: 'bad' })).rejects.toMatchObject({
      name: 'ApiError',
      status: 401,
      code: 'invalid_credentials',
      requestId: 'req-123',
    });
    expect(ApiError).toBeDefined();
  });

  it('sends bearer and CSRF headers only when session tokens are present', async () => {
    fetchMock.mockResolvedValue(jsonResponse([adminUser]));

    await api.users({ accessToken: 'access-secret', csrfToken: 'csrf-secret' });

    const init = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = new Headers(init.headers);
    expect(headers.get('Authorization')).toBe('Bearer access-secret');
    expect(headers.get('X-CSRF-Token')).toBe('csrf-secret');
    expect(init.credentials).toBe('include');

    fetchMock.mockClear();
    fetchMock.mockResolvedValue(
      jsonResponse({ status: 'ok', service: 'kerbsentra-api', version: '0.2.0' }),
    );
    await api.health();
    const anonymousHeaders = new Headers((fetchMock.mock.calls[0][1] as RequestInit).headers);
    expect(anonymousHeaders.has('Authorization')).toBe(false);
    expect(anonymousHeaders.has('X-CSRF-Token')).toBe(false);
  });

  it('reports malformed successful responses as invalid_response', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ unexpected: true }));

    await expect(api.health()).rejects.toMatchObject({
      code: 'invalid_response',
    });
  });

  it('validates Phase 5 detection responses and sends JSON payloads', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({
        rules: 8,
        active_rules: 6,
        enabled_versions: 6,
        rule_tests: 31,
        mapped_rules: 5,
        unmapped_rules: 1,
        by_severity: { high: 4 },
        techniques: [{ id: 'T1110', name: 'Brute Force' }],
        limitations: ['Synthetic fixtures only.'],
      }),
    );

    await expect(
      api.coverage({ accessToken: 'access-secret', csrfToken: 'csrf-secret' }),
    ).resolves.toMatchObject({ rule_tests: 31 });

    fetchMock.mockResolvedValue(jsonResponse({ valid: true, errors: [] }));
    await api.validateRule(
      { accessToken: 'access-secret', csrfToken: 'csrf-secret' },
      {
        source_type: 'native',
        definition: {
          schema_version: 1,
          event_codes: ['4625'],
          group_by: ['identity_name'],
          threshold: { count: 3, window_seconds: 300 },
        },
        mitre_techniques: [{ id: 'T1110', name: 'Brute Force' }],
      },
    );

    const init = fetchMock.mock.calls[1][1] as RequestInit;
    expect(init.method).toBe('POST');
    expect(JSON.parse(init.body as string)).toMatchObject({ source_type: 'native' });
  });

  it('exposes Retry-After on rate-limit errors', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(
        {
          error: {
            code: 'ratelimit.exceeded',
            message: 'Too many requests',
            request_id: 'req-429',
          },
        },
        429,
        { 'Retry-After': '12' },
      ),
    );

    await expect(api.health()).rejects.toMatchObject({
      code: 'ratelimit.exceeded',
      retryAfterSeconds: 12,
    });
  });

  it('refreshes and retries a safe GET once after a 401', async () => {
    const onUnauthorized = vi.fn().mockResolvedValue({
      accessToken: 'refreshed-access',
      csrfToken: 'refreshed-csrf',
    });
    const onForbidden = vi.fn();
    setApiAuthHandlers({ onUnauthorized, onForbidden });
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse(
          {
            error: { code: 'auth.token_expired', message: 'Expired', request_id: 'req-401' },
          },
          401,
        ),
      )
      .mockResolvedValueOnce(jsonResponse([adminUser]));

    await expect(
      api.users({ accessToken: 'old-access', csrfToken: 'old-csrf' }),
    ).resolves.toBeInstanceOf(Array);
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    const retryHeaders = new Headers((fetchMock.mock.calls[1][1] as RequestInit).headers);
    expect(retryHeaders.get('Authorization')).toBe('Bearer refreshed-access');
    expect(retryHeaders.get('X-CSRF-Token')).toBe('refreshed-csrf');
  });

  it('does not retry unsafe mutations after a 401', async () => {
    const onUnauthorized = vi.fn().mockResolvedValue({
      accessToken: 'refreshed-access',
      csrfToken: 'refreshed-csrf',
    });
    setApiAuthHandlers({ onUnauthorized, onForbidden: vi.fn() });
    fetchMock.mockResolvedValue(
      jsonResponse(
        {
          error: { code: 'auth.token_expired', message: 'Expired', request_id: 'req-401' },
        },
        401,
      ),
    );

    await expect(
      api.revokeSession({ accessToken: 'old-access', csrfToken: 'old-csrf' }, 'session-1'),
    ).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('reports 403 responses to the global forbidden handler', async () => {
    const onUnauthorized = vi.fn();
    const onForbidden = vi.fn();
    setApiAuthHandlers({ onUnauthorized, onForbidden });
    fetchMock.mockResolvedValue(
      jsonResponse(
        {
          error: {
            code: 'authz.function_denied',
            message: 'Function denied',
            request_id: 'req-403',
          },
        },
        403,
      ),
    );

    await expect(api.users({ accessToken: 'access', csrfToken: 'csrf' })).rejects.toMatchObject({
      status: 403,
      code: 'authz.function_denied',
    });
    expect(onForbidden).toHaveBeenCalledWith(expect.any(ApiError), {
      method: 'GET',
      path: '/api/v1/admin/users?limit=200',
    });
  });
});
