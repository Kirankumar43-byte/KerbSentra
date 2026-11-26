import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { formatApiError } from '@/lib/apiErrors';
import { api, ApiError, setApiAuthHandlers } from '@/services/api';

const fetchMock = vi.fn();
const tokens = { accessToken: 'access-token', csrfToken: 'csrf-token' };

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers(headers),
    json: vi.fn().mockResolvedValue(body),
  } as unknown as Response;
}

const user = {
  id: 'user-1',
  email: 'analyst@lab.local',
  display_name: 'Analyst',
  mfa_enabled: true,
  mfa_required: true,
  roles: ['soc_analyst'],
  permissions: ['users.read'],
};

const tokenResponse = {
  access_token: 'access-token',
  token_type: 'bearer',
  expires_in: 3600,
  csrf_token: 'csrf-token',
  user,
};

function lastBody(): Record<string, unknown> {
  const init = fetchMock.mock.calls.at(-1)?.[1] as RequestInit;
  return JSON.parse(init.body as string) as Record<string, unknown>;
}

describe('Phase 11 MFA API contract', () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    setApiAuthHandlers(null);
    vi.unstubAllGlobals();
  });

  it('returns the login challenge branch without issuing a token', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({
        mfa_required: true,
        challenge_token: 'challenge-token',
        expires_at: '2026-11-26T12:00:00Z',
        allowed_methods: ['totp', 'recovery_code'],
      }),
    );

    const result = await api.login({ email: user.email, password: 'password' });

    expect(result).toMatchObject({
      mfa_required: true,
      challenge_token: 'challenge-token',
      allowed_methods: ['totp', 'recovery_code'],
    });
    expect(result).not.toHaveProperty('access_token');
  });

  it('parses status, enrollment, activation, and disable responses', async () => {
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({
          enabled: true,
          required: true,
          pending: false,
          recovery_codes_remaining: 8,
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          method: 'totp',
          status: 'pending',
          secret: 'JBSWY3DPEHPK3PXP',
          uri: 'otpauth://totp/KERBSENTRA:analyst',
          recovery_codes: ['recovery-one'],
        }),
      )
      .mockResolvedValueOnce(jsonResponse({ enabled: true, required: true, pending: false }))
      .mockResolvedValueOnce(jsonResponse({ enabled: false, disabled: true }));

    await expect(api.mfaStatus(tokens)).resolves.toEqual({
      enabled: true,
      required: true,
      pending: false,
      recovery_codes_remaining: 8,
    });
    await expect(api.enrollMfa(tokens, { password: 'password' })).resolves.toMatchObject({
      method: 'totp',
      status: 'pending',
      secret: 'JBSWY3DPEHPK3PXP',
    });
    expect(lastBody()).toEqual({ password: 'password' });
    await expect(api.activateMfa(tokens, '123456')).resolves.toEqual({
      enabled: true,
      required: true,
      pending: false,
    });
    expect(lastBody()).toEqual({ code: '123456' });
    await expect(api.disableMfa(tokens, { password: 'password', code: '654321' })).resolves.toEqual(
      { enabled: false, disabled: true },
    );
    expect(lastBody()).toEqual({ password: 'password', code: '654321' });
  });

  it('sends exactly one MFA challenge factor and parses the token response', async () => {
    fetchMock.mockResolvedValue(jsonResponse(tokenResponse));

    await expect(
      api.challengeMfa({ challenge_token: 'challenge-token', code: '123456' }),
    ).resolves.toMatchObject({ user });
    expect(lastBody()).toEqual({ challenge_token: 'challenge-token', code: '123456' });
    expect(lastBody()).not.toHaveProperty('method');

    await expect(
      api.challengeMfa({ challenge_token: 'challenge-token', recovery_code: 'recovery-one' }),
    ).resolves.toMatchObject({ user });
    expect(lastBody()).toEqual({
      challenge_token: 'challenge-token',
      recovery_code: 'recovery-one',
    });
    expect(lastBody()).not.toHaveProperty('method');
  });

  it('parses regenerated recovery codes and admin reset status', async () => {
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({ recovery_codes: ['new-recovery-code'], recovery_codes_remaining: 8 }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          user_id: 'user-2',
          enabled: false,
          required: true,
          pending: false,
          recovery_codes_remaining: 0,
          revoked_sessions: 3,
        }),
      );

    await expect(api.regenerateMfaRecoveryCodes(tokens, '123456')).resolves.toEqual({
      recovery_codes: ['new-recovery-code'],
      recovery_codes_remaining: 8,
    });
    await expect(
      api.resetUserMfa(tokens, 'user-2', { reason: 'Lost authenticator', require_mfa: true }),
    ).resolves.toMatchObject({ user_id: 'user-2', required: true, revoked_sessions: 3 });
    expect(lastBody()).toEqual({ reason: 'Lost authenticator', require_mfa: true });
    expect(fetchMock.mock.calls.at(-1)?.[0] as string).toContain(
      '/api/v1/admin/users/user-2/mfa/reset',
    );
  });

  it('captures Retry-After and formats stable MFA denial codes safely', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(
        {
          error: {
            code: 'auth.mfa_rate_limited',
            message: 'internal limiter detail',
            request_id: 'req-429',
          },
        },
        429,
        { 'Retry-After': '15' },
      ),
    );

    await expect(api.mfaStatus(tokens)).rejects.toMatchObject({
      code: 'auth.mfa_rate_limited',
      retryAfterSeconds: 15,
    });
    expect(formatApiError(new ApiError(403, 'authz.function_denied', 'secret detail'))).toBe(
      'You do not have permission to perform this action.',
    );
    expect(formatApiError(new ApiError(403, 'authz.object_denied', 'secret detail'))).toBe(
      'You do not have access to this resource.',
    );
    expect(
      formatApiError(
        new ApiError(429, 'ratelimit.exceeded', 'internal limiter detail', undefined, undefined, 2),
      ),
    ).toBe('Too many requests. Try again in 2 seconds.');
  });
});
