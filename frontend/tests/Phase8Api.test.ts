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

const run = {
  id: 'run-1',
  subject_type: 'identity',
  subject_id: 'identity-1',
  status: 'completed',
  provider: 'ollama',
  model_name: 'qwen2.5:7b-instruct',
  request_sha256: 'a'.repeat(64),
  response: {
    summary: 'Fixture explanation',
    severity_rationale: 'Fixture rationale',
    evidence: [{ type: 'event', id: 'event-1' }],
    confidence: 0.72,
    confidence_basis: 'Fixture basis',
    investigation_steps: ['Review event-1'],
    limitations: ['Model-generated only'],
  },
  error: null,
  created_by: null,
  created_at: '2026-11-26T10:00:00Z',
  finished_at: '2026-11-26T10:00:01Z',
  model_generated: true,
  limitations: ['No response action was taken.'],
};

const configuration = {
  id: 'config-1',
  provider: 'ollama',
  model_name: 'qwen2.5:7b-instruct',
  base_url: 'http://127.0.0.1:11434',
  enabled: true,
  secret_configured: false,
  created_at: '2026-11-26T09:00:00Z',
  updated_at: '2026-11-26T09:00:00Z',
};

describe('Phase 8 AI API', () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('requests stored investigations with bearer and CSRF headers', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ items: [run], next_cursor: null, limitations: [] }));

    await expect(
      api.investigations(tokens, {
        limit: 25,
        subject_type: 'identity',
        subject_id: 'identity-1',
      }),
    ).resolves.toMatchObject({ items: [{ id: 'run-1' }] });

    const url = String(fetchMock.mock.calls[0][0]);
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = new Headers(init.headers);

    expect(url).toContain(
      '/api/v1/investigations?limit=25&subject_type=identity&subject_id=identity-1',
    );
    expect(headers.get('Authorization')).toBe('Bearer access-secret');
    expect(headers.get('X-CSRF-Token')).toBe('csrf-secret');
  });

  it('posts an investigation request and parses the validated response', async () => {
    fetchMock.mockResolvedValue(jsonResponse(run));

    await expect(
      api.createInvestigation(tokens, {
        subject_type: 'identity',
        subject_id: 'identity-1',
        focus: 'Summarize failures',
      }),
    ).resolves.toMatchObject({ status: 'completed' });

    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(init.method).toBe('POST');
    expect(init.body).toBe(
      '{"subject_type":"identity","subject_id":"identity-1","focus":"Summarize failures"}',
    );
    expect(String(fetchMock.mock.calls[0][0])).toContain('/api/v1/investigations');
  });

  it('reads and updates model configuration with CSRF protection', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ items: [configuration], limitations: [] }));
    fetchMock.mockResolvedValueOnce(jsonResponse(configuration));

    await expect(api.modelConfigurations(tokens)).resolves.toMatchObject({
      items: [{ id: 'config-1' }],
    });
    await expect(
      api.updateModelConfiguration(tokens, 'config-1', { enabled: false }),
    ).resolves.toMatchObject({ enabled: true });

    const readInit = fetchMock.mock.calls[0][1] as RequestInit;
    const updateInit = fetchMock.mock.calls[1][1] as RequestInit;
    expect(String(fetchMock.mock.calls[0][0])).toContain('/api/v1/model-configurations');
    expect(updateInit.method).toBe('PUT');
    expect(updateInit.body).toBe('{"enabled":false}');
    expect(new Headers(updateInit.headers).get('X-CSRF-Token')).toBe('csrf-secret');
    expect(readInit.method).toBe('GET');
  });
});
