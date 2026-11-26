import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { api } from '@/services/api';

const fetchMock = vi.fn();
const tokens = { accessToken: 'access-secret', csrfToken: 'csrf-secret' };

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(body),
  } as unknown as Response;
}

function bodyOf(init: RequestInit): Record<string, unknown> {
  const body = init.body as string | null;
  return JSON.parse(body ?? '{}') as Record<string, unknown>;
}

const indicator = {
  id: 'indicator-1',
  indicator_type: 'ip',
  value: '198.51.100.10',
  first_seen_at: '2026-11-26T10:00:00Z',
  data_class: 'synthetic_fixture',
};

const enrichment = {
  id: 'enrichment-1',
  indicator_id: indicator.id,
  provider: 'fixture',
  provider_ref: 'fixture-ip-1',
  fetched_at: '2026-11-26T10:00:00Z',
  expires_at: '2026-11-26T11:00:00Z',
  confidence: 0.86,
  attribution: 'synthetic-fixture-actor',
  reputation: 'suspicious',
  status: 'active',
};

const feedbackReview = {
  id: 'review-1',
  feedback_id: 'feedback-1',
  alert_id: 'alert-1',
  feedback_label: 'false_positive',
  feedback_reason: null,
  rule_key: 'WIN-LOGON-FAILURE',
  rule_version: '1.0.0',
  version_id: 'version-1',
  status: 'open',
  reason: null,
  reviewed_by: null,
  created_at: '2026-11-26T10:00:00Z',
  updated_at: '2026-11-26T10:00:00Z',
};

const qualityResult = {
  id: 'quality-1',
  run_id: 'run-1',
  method_version: 'phase10-quality-v1',
  status: 'needs_review',
  checks: [
    {
      code: 'missing_evidence_disclosed',
      passed: false,
      detail: 'Missing evidence was not disclosed.',
    },
  ],
  recommendations: ['Collect additional authentication telemetry.'],
  created_at: '2026-11-26T10:00:00Z',
  limitations: [],
};

describe('Phase 10 API client', () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('calls intel status, enrichment, list, and detail endpoints without provider secrets', async () => {
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({
          provider: '',
          configured: false,
          provider_state: 'not_configured',
          cache_ttl_seconds: 300,
          max_indicators: 50,
          limitations: [],
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          indicator: null,
          enrichments: [],
          status: 'not_configured',
          limitations: ['No provider is configured.'],
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ items: [indicator], next_cursor: null, limitations: [] }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ indicator, enrichments: [enrichment], limitations: [] }),
      );

    await api.intelStatus(tokens);
    await api.enrichIndicator(tokens, { indicator_type: 'ip', value: '198.51.100.10' });
    await api.intelIndicators(tokens, { limit: 25 });
    await api.intelIndicatorDetail(tokens, indicator.id);

    expect(String(fetchMock.mock.calls[0][0])).toContain('/api/v1/intel/status');
    expect(String(fetchMock.mock.calls[1][0])).toContain('/api/v1/intel/enrich');
    expect((fetchMock.mock.calls[1][1] as RequestInit).method).toBe('POST');
    expect(bodyOf(fetchMock.mock.calls[1][1] as RequestInit)).toEqual({
      indicator_type: 'ip',
      value: '198.51.100.10',
    });
    expect(String(fetchMock.mock.calls[2][0])).toContain('/api/v1/intel/indicators?limit=25');
    expect(String(fetchMock.mock.calls[3][0])).toContain(
      `/api/v1/intel/indicators/${encodeURIComponent(indicator.id)}`,
    );
  });

  it('calls workbench and feedback review endpoints', async () => {
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse({
          coverage_categories: { covered: 1 },
          coverage_rules: [],
          telemetry_gaps: [],
          feedback_reviews: [feedbackReview],
          limitations: [],
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ items: [feedbackReview], next_cursor: null, limitations: [] }),
      )
      .mockResolvedValueOnce(jsonResponse(feedbackReview));

    await api.detectionWorkbench(tokens);
    await api.feedbackReviews(tokens, { limit: 25 });
    await api.reviewFeedback(tokens, feedbackReview.feedback_id, {
      decision: 'rule_change_proposed',
      reason: 'Review threshold with immutable version workflow.',
    });

    expect(String(fetchMock.mock.calls[0][0])).toContain('/api/v1/detection-workbench');
    expect(String(fetchMock.mock.calls[1][0])).toContain(
      '/api/v1/detection-feedback/reviews?limit=25',
    );
    expect(String(fetchMock.mock.calls[2][0])).toContain(
      `/api/v1/detection-feedback/${encodeURIComponent(feedbackReview.feedback_id)}/review`,
    );
    expect(bodyOf(fetchMock.mock.calls[2][1] as RequestInit)).toEqual({
      decision: 'rule_change_proposed',
      reason: 'Review threshold with immutable version workflow.',
    });
  });

  it('calls deterministic quality-check endpoints', async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(qualityResult))
      .mockResolvedValueOnce(
        jsonResponse({ items: [qualityResult], next_cursor: null, limitations: [] }),
      );

    await api.runQualityCheck(tokens, 'run-1');
    await api.qualityChecks(tokens, 'run-1', { limit: 25 });

    expect(String(fetchMock.mock.calls[0][0])).toContain(
      '/api/v1/investigations/run-1/quality-checks',
    );
    expect((fetchMock.mock.calls[0][1] as RequestInit).method).toBe('POST');
    expect(String(fetchMock.mock.calls[1][0])).toContain(
      '/api/v1/investigations/run-1/quality-checks?limit=25',
    );
  });
});
