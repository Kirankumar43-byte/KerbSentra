import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { api } from '@/services/api';

const fetchMock = vi.fn();

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(body),
  } as unknown as Response;
}

const tokens = { accessToken: 'access-secret', csrfToken: 'csrf-secret' };

const identityRiskOverviewResponse = {
  items: [],
  next_cursor: null,
  limitations: [],
};

const analyticsOperationResult = {
  action: 'risk_recalculate',
  scope: 'identity',
  identities_processed: 1,
  records_created: 1,
  limitations: [],
};

describe('Phase 7 analytics API', () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('requests identity risk overview with bearer and CSRF headers', async () => {
    fetchMock.mockResolvedValue(jsonResponse(identityRiskOverviewResponse));

    await expect(
      api.identityRiskOverview(tokens, { limit: 25, category: 'High', cursor: null }),
    ).resolves.toMatchObject({ items: [] });

    const url = String(fetchMock.mock.calls[0][0]);
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = new Headers(init.headers);

    expect(url).toContain('/api/v1/analytics/identity-risk?limit=25&category=High');
    expect(headers.get('Authorization')).toBe('Bearer access-secret');
    expect(headers.get('X-CSRF-Token')).toBe('csrf-secret');
    expect(init.credentials).toBe('include');
  });

  it('posts a risk recalculation payload with CSRF protection', async () => {
    fetchMock.mockResolvedValue(jsonResponse(analyticsOperationResult));

    await expect(api.recalculateRisk(tokens, { identity_id: 'identity-1' })).resolves.toMatchObject(
      { action: 'risk_recalculate' },
    );

    const init = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = new Headers(init.headers);

    expect(init.method).toBe('POST');
    expect(init.body).toBe('{"identity_id":"identity-1"}');
    expect(headers.get('X-CSRF-Token')).toBe('csrf-secret');
    expect(headers.get('Authorization')).toBe('Bearer access-secret');
  });
});
