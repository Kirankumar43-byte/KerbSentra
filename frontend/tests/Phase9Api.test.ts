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

function bodyObject(init: RequestInit): Record<string, unknown> {
  return JSON.parse(typeof init.body === 'string' ? init.body : '{}') as Record<string, unknown>;
}

const incident = {
  id: 'incident-1',
  title: 'Suspicious privileged logon',
  severity: 'high',
  status: 'new',
  assigned_to: null,
  opened_by: null,
  closed_at: null,
  closure_summary: null,
  created_at: '2026-11-26T10:00:00Z',
  updated_at: '2026-11-26T10:00:00Z',
  alert_ids: ['alert-1'],
  normalized_event_ids: ['event-1'],
  evidence_count: 1,
};

const evidence = {
  id: 'evidence-1',
  incident_id: 'incident-1',
  normalized_event_id: 'event-1',
  sha256: 'a'.repeat(64),
  source_type: 'event',
  source_identifier: 'event-1',
  collected_at: '2026-11-26T10:05:00Z',
  collected_by: null,
  mime_type: 'application/json',
  byte_size: 128,
  original_filename: null,
  data_class: 'synthetic_fixture',
};

const approval = {
  id: 'approval-1',
  incident_id: 'incident-1',
  playbook_id: 'playbook-1',
  requested_by: null,
  approved_by: null,
  target_type: 'identity',
  target_identifier: 'svc_backup',
  environment_name: 'local-simulation',
  status: 'pending',
  reason: 'Contain compromised account in simulation.',
  decided_at: null,
  expires_at: '2026-11-26T10:20:00Z',
  consumed_at: null,
  created_at: '2026-11-26T10:10:00Z',
  limitations: [],
};

const execution = {
  id: 'execution-1',
  approval_id: 'approval-1',
  incident_id: 'incident-1',
  playbook_id: 'playbook-1',
  mode: 'simulation',
  status: 'succeeded',
  started_at: '2026-11-26T10:11:00Z',
  finished_at: '2026-11-26T10:11:01Z',
  result: { simulated: true },
  rollback_detail: null,
  actor_user_id: null,
  created_at: '2026-11-26T10:11:00Z',
  limitations: ['No live action was performed.'],
};

describe('Phase 9 API', () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('lists and creates incidents with bearer and CSRF headers', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ items: [incident], next_cursor: null, limitations: [] }),
    );
    fetchMock.mockResolvedValueOnce(jsonResponse(incident, 201));

    await expect(
      api.incidents(tokens, { limit: 25, status: 'new', severity: 'high' }),
    ).resolves.toMatchObject({ items: [{ id: 'incident-1' }] });
    await expect(
      api.createIncident(tokens, {
        title: 'Suspicious privileged logon',
        severity: 'high',
        alert_id: 'alert-1',
      }),
    ).resolves.toMatchObject({ status: 'new' });

    const listUrl = String(fetchMock.mock.calls[0][0]);
    const listInit = fetchMock.mock.calls[0][1] as RequestInit;
    const createInit = fetchMock.mock.calls[1][1] as RequestInit;

    expect(listUrl).toContain('/api/v1/incidents?limit=25&status=new&severity=high');
    expect(new Headers(listInit.headers).get('Authorization')).toBe('Bearer access-secret');
    expect(new Headers(listInit.headers).get('X-CSRF-Token')).toBe('csrf-secret');
    expect(createInit.method).toBe('POST');
    expect(bodyObject(createInit)).toEqual({
      title: 'Suspicious privileged logon',
      severity: 'high',
      alert_id: 'alert-1',
    });
  });

  it('verifies evidence and records a response decision and execution', async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        evidence_id: 'evidence-1',
        expected_sha256: evidence.sha256,
        actual_sha256: evidence.sha256,
        matched: true,
        verified_at: '2026-11-26T10:06:00Z',
        limitations: [],
      }),
    );
    fetchMock.mockResolvedValueOnce(jsonResponse({ ...approval, status: 'approved' }));
    fetchMock.mockResolvedValueOnce(jsonResponse(execution, 201));

    await expect(api.verifyEvidence(tokens, 'evidence-1')).resolves.toMatchObject({
      matched: true,
    });
    await expect(
      api.decideResponseRequest(tokens, 'approval-1', { decision: 'approve' }),
    ).resolves.toMatchObject({ status: 'approved' });
    await expect(api.executeResponse(tokens, 'approval-1')).resolves.toMatchObject({
      mode: 'simulation',
    });

    expect(String(fetchMock.mock.calls[0][0])).toContain('/api/v1/evidence/evidence-1/verify');
    expect((fetchMock.mock.calls[0][1] as RequestInit).method).toBe('POST');
    expect(bodyObject(fetchMock.mock.calls[1][1] as RequestInit)).toEqual({
      decision: 'approve',
    });
    expect(String(fetchMock.mock.calls[2][0])).toContain(
      '/api/v1/response/requests/approval-1/execute',
    );
  });
});
