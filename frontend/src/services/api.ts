import { API_BASE_URL, API_TIMEOUT_MS, CSRF_HEADER_NAME } from '@/config';
import {
  alertListResponseSchema,
  alertViewSchema,
  analyticsOperationResultSchema,
  apiErrorPayloadSchema,
  assetInvestigationViewSchema,
  assetListResponseSchema,
  auditLogViewSchema,
  behaviorAnomalyListResponseSchema,
  correlationListResponseSchema,
  coverageResponseSchema,
  detectionRuleViewSchema,
  detectionWorkbenchResponseSchema,
  feedbackReviewListResponseSchema,
  feedbackReviewViewSchema,
  evidenceCustodyResponseSchema,
  evidenceDownloadViewSchema,
  evidenceListResponseSchema,
  evidenceVerifyViewSchema,
  evidenceViewSchema,
  eventDetailViewSchema,
  eventListResponseSchema,
  fixtureIngestResultSchema,
  graphResponseSchema,
  healthResponseSchema,
  incidentEventViewSchema,
  incidentListResponseSchema,
  incidentNoteViewSchema,
  incidentReportViewSchema,
  incidentTimelineResponseSchema,
  incidentViewSchema,
  intelEnrichResponseSchema,
  intelIndicatorDetailResponseSchema,
  intelIndicatorListResponseSchema,
  intelStatusResponseSchema,
  identityInvestigationViewSchema,
  identityListResponseSchema,
  identityRiskProfileViewSchema,
  integrationOperationResultSchema,
  integrationStatusListResponseSchema,
  investigationRunListResponseSchema,
  investigationRunViewSchema,
  labAuthorizationListResponseSchema,
  labAuthorizationViewSchema,
  labStatusViewSchema,
  loginResultSchema,
  messageResponseSchema,
  mfaActivationResponseSchema,
  mfaAdminResetResponseSchema,
  mfaDisableResponseSchema,
  mfaEnrollResponseSchema,
  mfaRecoveryRegenerateResponseSchema,
  mfaStatusSchema,
  modelConfigurationListResponseSchema,
  modelConfigurationViewSchema,
  playbookListResponseSchema,
  privilegeExposureListResponseSchema,
  qualityCheckListResponseSchema,
  qualityCheckResultViewSchema,
  responseApprovalViewSchema,
  responseExecutionViewSchema,
  responseRequestListResponseSchema,
  rawEventViewSchema,
  readyResponseSchema,
  replayResponseSchema,
  riskOverviewResponseSchema,
  ruleListResponseSchema,
  ruleTestRunResponseSchema,
  sessionViewSchema,
  telemetryGapsResponseSchema,
  telemetryHealthResponseSchema,
  timelineResponseSchema,
  tokenResponseSchema,
  userAdminViewSchema,
  userViewSchema,
  validationResponseSchema,
  windowsEndpointsResponseSchema,
  type AlertFeedbackPayload,
  type AlertListResponse,
  type AlertNotePayload,
  type AlertQuery,
  type AlertUpdatePayload,
  type AlertView,
  type AnalyticsOperationResult,
  type AssetInvestigationView,
  type AssetListResponse,
  type AssetQuery,
  type AuditLogView,
  type BehaviorAnomalyListResponse,
  type BehaviorAnomalyQuery,
  type CorrelationGraphQuery,
  type CorrelationListQuery,
  type CorrelationListResponse,
  type CorrelationReplayQuery,
  type CoverageResponse,
  type DetectionRuleView,
  type DetectionWorkbenchResponse,
  type EventDetailView,
  type EventListResponse,
  type EventQuery,
  type EvidenceCustodyResponse,
  type EvidenceDownloadView,
  type EvidenceListResponse,
  type EvidenceUploadPayload,
  type EvidenceVerifyView,
  type EvidenceView,
  type FeedbackReviewListResponse,
  type FeedbackReviewPayload,
  type FeedbackReviewQuery,
  type FeedbackReviewView,
  type FixtureIngestPayload,
  type FixtureIngestResult,
  type GraphResponse,
  type IncidentCreatePayload,
  type IncidentEventPayload,
  type IncidentEventView,
  type IncidentListResponse,
  type IncidentNotePayload,
  type IncidentNoteView,
  type IncidentQuery,
  type IncidentReportView,
  type IncidentTimelineResponse,
  type IncidentTransitionPayload,
  type IncidentView,
  type HealthResponse,
  type IntelEnrichPayload,
  type IntelEnrichResponse,
  type IntelIndicatorDetailResponse,
  type IntelIndicatorListResponse,
  type IntelIndicatorQuery,
  type IntelStatusResponse,
  type IdentityInvestigationView,
  type IdentityListResponse,
  type IdentityQuery,
  type IdentityRiskProfileView,
  type IntegrationOperationPayload,
  type IntegrationOperationResult,
  type IntegrationStatusListResponse,
  type InvestigationCreatePayload,
  type InvestigationRunListResponse,
  type InvestigationRunQuery,
  type InvestigationRunView,
  type LabAuthorizationListResponse,
  type LabAuthorizationPayload,
  type LabAuthorizationView,
  type LabStatusView,
  type LoginPayload,
  type LoginResult,
  type MfaActivationResponse,
  type MfaAdminResetResponse,
  type MfaChallengePayload,
  type MfaDisablePayload,
  type MfaDisableResponse,
  type MfaEnrollPayload,
  type MfaEnrollResponse,
  type MfaRecoveryRegenerateResponse,
  type MfaResetPayload,
  type MfaStatus,
  type ModelConfigurationListResponse,
  type ModelConfigurationUpdatePayload,
  type ModelConfigurationView,
  type PlaybookListResponse,
  type PrivilegeExposureListResponse,
  type PrivilegeExposureQuery,
  type QualityCheckListResponse,
  type QualityCheckQuery,
  type QualityCheckResultView,
  type RawEventView,
  type ReadyResponse,
  type ReplayPayload,
  type ReplayResponse,
  type ResponseApprovalView,
  type ResponseDecisionPayload,
  type ResponseExecutionView,
  type ResponseRequestListResponse,
  type ResponseRequestPayload,
  type ResponseRequestQuery,
  type RiskOverviewQuery,
  type RiskOverviewResponse,
  type RiskRecalculateQuery,
  type RuleCreatePayload,
  type RuleListResponse,
  type RuleTestRunResponse,
  type RuleUpdatePayload,
  type RuleValidationPayload,
  type RuleVersionCreatePayload,
  type SessionView,
  type SigmaImportPayload,
  type TelemetryGapsResponse,
  type TelemetryHealthResponse,
  type TimelineQuery,
  type TimelineResponse,
  type TokenResponse,
  type UserAdminView,
  type UserView,
  type ValidationResponse,
  type WindowsEndpointsResponse,
} from '@/types/api';
import type { ZodType } from 'zod';

export interface SessionTokens {
  accessToken: string | null;
  csrfToken: string | null;
}

export interface ApiErrorDetail {
  location?: string;
  message?: string;
  type?: string;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly details?: ApiErrorDetail[];
  readonly retryAfterSeconds: number | null;

  constructor(
    status: number,
    code: string,
    message: string,
    requestId?: string,
    details?: ApiErrorDetail[],
    retryAfterSeconds: number | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

interface RequestOptions {
  method?: string;
  body?: string;
  auth?: boolean;
  csrf?: boolean;
}

export interface ApiRequestContext {
  method: string;
  path: string;
}

export interface ApiAuthHandlers {
  onUnauthorized(error: ApiError, request: ApiRequestContext): Promise<SessionTokens | null>;
  onForbidden(error: ApiError, request: ApiRequestContext): void;
}

let authHandlers: ApiAuthHandlers | null = null;

export function setApiAuthHandlers(handlers: ApiAuthHandlers | null): void {
  authHandlers = handlers;
}

function retryAfterSeconds(response: Response): number | null {
  const raw = response.headers.get('Retry-After');
  if (!raw) {
    return null;
  }
  const seconds = Number(raw);
  return Number.isFinite(seconds) && seconds >= 0 ? seconds : null;
}

function isSafeMethod(method: string): boolean {
  return method === 'GET' || method === 'HEAD' || method === 'OPTIONS';
}

const anonymousTokens: SessionTokens = { accessToken: null, csrfToken: null };

function buildUrl(path: string): string {
  return `${API_BASE_URL}${path}`;
}

function toApiError(status: number, payload: unknown, retryAfter: number | null): ApiError {
  const parsed = apiErrorPayloadSchema.safeParse(payload);
  if (!parsed.success) {
    return new ApiError(
      status,
      `http_${status}`,
      'the request could not be completed',
      undefined,
      undefined,
      retryAfter,
    );
  }
  const { code, message, request_id, details } = parsed.data.error;
  return new ApiError(status, code, message, request_id, details, retryAfter);
}

async function request<T>(
  path: string,
  schema: ZodType<T>,
  options: RequestOptions = {},
  tokens: SessionTokens = anonymousTokens,
  allowAuthRetry = true,
): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
  const headers = new Headers({ Accept: 'application/json' });

  if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json');
  }
  if (options.auth !== false && tokens.accessToken) {
    headers.set('Authorization', `Bearer ${tokens.accessToken}`);
  }
  if (options.csrf !== false && tokens.csrfToken) {
    headers.set(CSRF_HEADER_NAME, tokens.csrfToken);
  }

  try {
    const response = await fetch(buildUrl(path), {
      method: options.method ?? 'GET',
      body: options.body,
      headers,
      credentials: 'include',
      cache: 'no-store',
      signal: controller.signal,
    });
    const payload: unknown = await response.json().catch(() => null);

    if (!response.ok) {
      const error = toApiError(response.status, payload, retryAfterSeconds(response));
      const method = options.method ?? 'GET';
      if (error.status === 401 && options.auth !== false && authHandlers) {
        const requestContext: ApiRequestContext = { method, path };
        if (isSafeMethod(method) && allowAuthRetry) {
          const refreshed = await authHandlers.onUnauthorized(error, requestContext);
          if (refreshed) {
            return request(path, schema, options, refreshed, false);
          }
        } else {
          await authHandlers.onUnauthorized(error, requestContext);
        }
      }
      if (error.status === 403 && options.auth !== false && authHandlers) {
        authHandlers.onForbidden(error, { method, path });
      }
      throw error;
    }

    const parsed = schema.safeParse(payload);
    if (!parsed.success) {
      throw new ApiError(
        response.status,
        'invalid_response',
        'unexpected response from the server',
      );
    }
    return parsed.data;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(0, 'timeout', 'the server did not respond in time');
    }
    throw new ApiError(0, 'network_error', 'the KERBSENTRA API is unavailable');
  } finally {
    clearTimeout(timeoutId);
  }
}

export const api = {
  login(payload: LoginPayload): Promise<LoginResult> {
    return request(
      '/api/v1/auth/login',
      loginResultSchema,
      { method: 'POST', body: JSON.stringify(payload), auth: false, csrf: false },
      anonymousTokens,
    );
  },

  mfaStatus(tokens: SessionTokens): Promise<MfaStatus> {
    return request('/api/v1/auth/mfa/status', mfaStatusSchema, {}, tokens);
  },

  enrollMfa(tokens: SessionTokens, payload: MfaEnrollPayload = {}): Promise<MfaEnrollResponse> {
    return request(
      '/api/v1/auth/mfa/enroll',
      mfaEnrollResponseSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  activateMfa(tokens: SessionTokens, code: string): Promise<MfaActivationResponse> {
    return request(
      '/api/v1/auth/mfa/activate',
      mfaActivationResponseSchema,
      { method: 'POST', body: JSON.stringify({ code }) },
      tokens,
    );
  },

  challengeMfa(payload: MfaChallengePayload): Promise<TokenResponse> {
    return request(
      '/api/v1/auth/mfa/challenge',
      tokenResponseSchema,
      { method: 'POST', body: JSON.stringify(payload), auth: false },
      anonymousTokens,
    );
  },

  disableMfa(tokens: SessionTokens, payload: MfaDisablePayload): Promise<MfaDisableResponse> {
    return request(
      '/api/v1/auth/mfa/disable',
      mfaDisableResponseSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  regenerateMfaRecoveryCodes(
    tokens: SessionTokens,
    code: string,
  ): Promise<MfaRecoveryRegenerateResponse> {
    return request(
      '/api/v1/auth/mfa/recovery-codes/regenerate',
      mfaRecoveryRegenerateResponseSchema,
      { method: 'POST', body: JSON.stringify({ code }) },
      tokens,
    );
  },

  resetUserMfa(
    tokens: SessionTokens,
    userId: string,
    payload: MfaResetPayload,
  ): Promise<MfaAdminResetResponse> {
    return request(
      `/api/v1/admin/users/${encodeURIComponent(userId)}/mfa/reset`,
      mfaAdminResetResponseSchema,
      {
        method: 'POST',
        body: JSON.stringify({
          reason: payload.reason,
          require_mfa: payload.require_mfa ?? false,
        }),
      },
      tokens,
    );
  },

  refresh(csrfToken: string): Promise<TokenResponse> {
    return request(
      '/api/v1/auth/refresh',
      tokenResponseSchema,
      { method: 'POST', auth: false },
      { accessToken: null, csrfToken },
    );
  },

  me(tokens: SessionTokens): Promise<UserView> {
    return request('/api/v1/auth/me', userViewSchema, {}, tokens);
  },

  logout(tokens: SessionTokens): Promise<{ status: string; message: string }> {
    return request('/api/v1/auth/logout', messageResponseSchema, { method: 'POST' }, tokens);
  },

  health(): Promise<HealthResponse> {
    return request('/api/v1/health', healthResponseSchema, { auth: false, csrf: false });
  },

  ready(): Promise<ReadyResponse> {
    return request('/api/v1/ready', readyResponseSchema, { auth: false, csrf: false });
  },

  users(tokens: SessionTokens, limit = 200): Promise<UserAdminView[]> {
    return request(`/api/v1/admin/users?limit=${limit}`, userAdminViewSchema.array(), {}, tokens);
  },

  sessions(tokens: SessionTokens, limit = 500): Promise<SessionView[]> {
    return request(`/api/v1/admin/sessions?limit=${limit}`, sessionViewSchema.array(), {}, tokens);
  },

  audit(
    tokens: SessionTokens,
    options: { action?: string; actorUserId?: string; limit?: number } = {},
  ): Promise<AuditLogView[]> {
    const params = new URLSearchParams();
    params.set('limit', String(options.limit ?? 100));
    if (options.action) {
      params.set('action', options.action);
    }
    if (options.actorUserId) {
      params.set('actor_user_id', options.actorUserId);
    }
    return request(
      `/api/v1/admin/audit?${params.toString()}`,
      auditLogViewSchema.array(),
      {},
      tokens,
    );
  },

  events(tokens: SessionTokens, query: EventQuery = {}): Promise<EventListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 50));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['start', query.start],
      ['end', query.end],
      ['source_type', query.sourceType],
      ['source_name', query.sourceName],
      ['event_code', query.eventCode],
      ['outcome', query.outcome],
      ['data_class', query.dataClass],
      ['identity_name', query.identityName],
      ['asset_name', query.assetName],
      ['source_ip', query.sourceIp],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(`/api/v1/events?${params.toString()}`, eventListResponseSchema, {}, tokens);
  },

  eventDetail(tokens: SessionTokens, eventId: string): Promise<EventDetailView> {
    return request(
      `/api/v1/events/${encodeURIComponent(eventId)}`,
      eventDetailViewSchema,
      {},
      tokens,
    );
  },

  rawEvent(tokens: SessionTokens, eventId: string): Promise<RawEventView> {
    return request(
      `/api/v1/events/${encodeURIComponent(eventId)}/raw`,
      rawEventViewSchema,
      {},
      tokens,
    );
  },

  telemetryHealth(tokens: SessionTokens): Promise<TelemetryHealthResponse> {
    return request('/api/v1/telemetry/health', telemetryHealthResponseSchema, {}, tokens);
  },

  telemetryGaps(tokens: SessionTokens): Promise<TelemetryGapsResponse> {
    return request('/api/v1/telemetry/gaps', telemetryGapsResponseSchema, {}, tokens);
  },

  rules(tokens: SessionTokens): Promise<RuleListResponse> {
    return request('/api/v1/rules', ruleListResponseSchema, {}, tokens);
  },

  ruleDetail(tokens: SessionTokens, ruleId: string): Promise<DetectionRuleView> {
    return request(
      `/api/v1/rules/${encodeURIComponent(ruleId)}`,
      detectionRuleViewSchema,
      {},
      tokens,
    );
  },

  validateRule(tokens: SessionTokens, payload: RuleValidationPayload): Promise<ValidationResponse> {
    return request(
      '/api/v1/rules/validate',
      validationResponseSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  createRule(tokens: SessionTokens, payload: RuleCreatePayload): Promise<DetectionRuleView> {
    return request(
      '/api/v1/rules',
      detectionRuleViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  importSigmaRule(tokens: SessionTokens, payload: SigmaImportPayload): Promise<DetectionRuleView> {
    return request(
      '/api/v1/rules/import-sigma',
      detectionRuleViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  createRuleVersion(
    tokens: SessionTokens,
    ruleId: string,
    payload: RuleVersionCreatePayload,
  ): Promise<DetectionRuleView> {
    return request(
      `/api/v1/rules/${encodeURIComponent(ruleId)}/versions`,
      detectionRuleViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  updateRule(
    tokens: SessionTokens,
    ruleId: string,
    payload: RuleUpdatePayload,
  ): Promise<DetectionRuleView> {
    return request(
      `/api/v1/rules/${encodeURIComponent(ruleId)}`,
      detectionRuleViewSchema,
      { method: 'PATCH', body: JSON.stringify(payload) },
      tokens,
    );
  },

  ruleTests(tokens: SessionTokens, ruleId: string): Promise<RuleTestRunResponse> {
    return request(
      `/api/v1/rules/${encodeURIComponent(ruleId)}/tests`,
      ruleTestRunResponseSchema,
      {},
      tokens,
    );
  },

  runRuleTests(tokens: SessionTokens, ruleId: string): Promise<RuleTestRunResponse> {
    return request(
      `/api/v1/rules/${encodeURIComponent(ruleId)}/tests/run`,
      ruleTestRunResponseSchema,
      { method: 'POST' },
      tokens,
    );
  },

  replayRule(
    tokens: SessionTokens,
    ruleId: string,
    payload: ReplayPayload,
  ): Promise<ReplayResponse> {
    return request(
      `/api/v1/rules/${encodeURIComponent(ruleId)}/replay`,
      replayResponseSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  alerts(tokens: SessionTokens, query: AlertQuery = {}): Promise<AlertListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 50));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['status', query.status],
      ['severity', query.severity],
      ['rule_key', query.ruleKey],
      ['identity_name', query.identityName],
      ['asset_name', query.assetName],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(`/api/v1/alerts?${params.toString()}`, alertListResponseSchema, {}, tokens);
  },

  alertDetail(tokens: SessionTokens, alertId: string): Promise<AlertView> {
    return request(`/api/v1/alerts/${encodeURIComponent(alertId)}`, alertViewSchema, {}, tokens);
  },

  updateAlert(
    tokens: SessionTokens,
    alertId: string,
    payload: AlertUpdatePayload,
  ): Promise<AlertView> {
    return request(
      `/api/v1/alerts/${encodeURIComponent(alertId)}`,
      alertViewSchema,
      { method: 'PATCH', body: JSON.stringify(payload) },
      tokens,
    );
  },

  alertFeedback(
    tokens: SessionTokens,
    alertId: string,
    payload: AlertFeedbackPayload,
  ): Promise<AlertView> {
    return request(
      `/api/v1/alerts/${encodeURIComponent(alertId)}/feedback`,
      alertViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  alertNote(tokens: SessionTokens, alertId: string, payload: AlertNotePayload): Promise<AlertView> {
    return request(
      `/api/v1/alerts/${encodeURIComponent(alertId)}/notes`,
      alertViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  coverage(tokens: SessionTokens): Promise<CoverageResponse> {
    return request('/api/v1/coverage', coverageResponseSchema, {}, tokens);
  },

  integrationStatuses(tokens: SessionTokens): Promise<IntegrationStatusListResponse> {
    return request('/api/v1/integrations/status', integrationStatusListResponseSchema, {}, tokens);
  },

  validateIntegration(
    tokens: SessionTokens,
    payload: IntegrationOperationPayload,
  ): Promise<IntegrationOperationResult> {
    return request(
      '/api/v1/integrations/validate',
      integrationOperationResultSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  syncIntegration(
    tokens: SessionTokens,
    payload: IntegrationOperationPayload,
  ): Promise<IntegrationOperationResult> {
    return request(
      '/api/v1/integrations/sync',
      integrationOperationResultSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  ingestWazuhFixture(
    tokens: SessionTokens,
    payload: FixtureIngestPayload,
  ): Promise<FixtureIngestResult> {
    return request(
      '/api/v1/integrations/ingest-fixture',
      fixtureIngestResultSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  windowsEndpoints(tokens: SessionTokens): Promise<WindowsEndpointsResponse> {
    return request(
      '/api/v1/integrations/windows-endpoints',
      windowsEndpointsResponseSchema,
      {},
      tokens,
    );
  },

  identities(tokens: SessionTokens, query: IdentityQuery = {}): Promise<IdentityListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    if (query.cursor) {
      params.set('cursor', query.cursor);
    }
    if (query.source) {
      params.set('source', query.source);
    }
    if (query.kind) {
      params.set('kind', query.kind);
    }
    return request(
      `/api/v1/identities?${params.toString()}`,
      identityListResponseSchema,
      {},
      tokens,
    );
  },

  assets(tokens: SessionTokens, query: AssetQuery = {}): Promise<AssetListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    if (query.cursor) {
      params.set('cursor', query.cursor);
    }
    if (query.source) {
      params.set('source', query.source);
    }
    if (query.assetType) {
      params.set('asset_type', query.assetType);
    }
    return request(`/api/v1/assets?${params.toString()}`, assetListResponseSchema, {}, tokens);
  },

  labStatus(tokens: SessionTokens): Promise<LabStatusView> {
    return request('/api/v1/lab/status', labStatusViewSchema, {}, tokens);
  },

  labAuthorizations(tokens: SessionTokens): Promise<LabAuthorizationListResponse> {
    return request('/api/v1/lab/authorizations', labAuthorizationListResponseSchema, {}, tokens);
  },

  createLabAuthorization(
    tokens: SessionTokens,
    payload: LabAuthorizationPayload,
  ): Promise<LabAuthorizationView> {
    return request(
      '/api/v1/lab/authorizations',
      labAuthorizationViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  revokeLabAuthorization(
    tokens: SessionTokens,
    authorizationId: string,
  ): Promise<LabAuthorizationView> {
    return request(
      `/api/v1/lab/authorizations/${encodeURIComponent(authorizationId)}/revoke`,
      labAuthorizationViewSchema,
      { method: 'POST' },
      tokens,
    );
  },

  revokeSession(
    tokens: SessionTokens,
    sessionId: string,
  ): Promise<{ status: string; message: string }> {
    return request(
      `/api/v1/admin/sessions/${encodeURIComponent(sessionId)}/revoke`,
      messageResponseSchema,
      { method: 'POST' },
      tokens,
    );
  },

  identityRiskOverview(
    tokens: SessionTokens,
    query: RiskOverviewQuery = {},
  ): Promise<RiskOverviewResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['category', query.category],
      ['status', query.status],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(
      `/api/v1/analytics/identity-risk?${params.toString()}`,
      riskOverviewResponseSchema,
      {},
      tokens,
    );
  },

  identityAnomalies(
    tokens: SessionTokens,
    query: BehaviorAnomalyQuery = {},
  ): Promise<BehaviorAnomalyListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['identity_id', query.identity_id],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(
      `/api/v1/analytics/identity-anomalies?${params.toString()}`,
      behaviorAnomalyListResponseSchema,
      {},
      tokens,
    );
  },

  privilegeExposure(
    tokens: SessionTokens,
    query: PrivilegeExposureQuery = {},
  ): Promise<PrivilegeExposureListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    const values: Array<[string, string | null | undefined]> = [['cursor', query.cursor]];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    if (query.verified_only !== undefined) {
      params.set('verified_only', String(query.verified_only));
    }
    return request(
      `/api/v1/analytics/privilege-exposure?${params.toString()}`,
      privilegeExposureListResponseSchema,
      {},
      tokens,
    );
  },

  recalculateRisk(
    tokens: SessionTokens,
    query: RiskRecalculateQuery = {},
  ): Promise<AnalyticsOperationResult> {
    const body: Record<string, string> = {};
    if (query.identity_id) {
      body.identity_id = query.identity_id;
    }
    return request(
      '/api/v1/analytics/risk/recalculate',
      analyticsOperationResultSchema,
      { method: 'POST', body: JSON.stringify(body) },
      tokens,
    );
  },

  replayCorrelations(
    tokens: SessionTokens,
    query: CorrelationReplayQuery = {},
  ): Promise<AnalyticsOperationResult> {
    const body: Record<string, string> = {};
    if (query.start) {
      body.start = query.start;
    }
    if (query.end) {
      body.end = query.end;
    }
    return request(
      '/api/v1/analytics/correlation/replay',
      analyticsOperationResultSchema,
      { method: 'POST', body: JSON.stringify(body) },
      tokens,
    );
  },

  identityRiskProfile(tokens: SessionTokens, identityId: string): Promise<IdentityRiskProfileView> {
    return request(
      `/api/v1/identities/${encodeURIComponent(identityId)}/risk`,
      identityRiskProfileViewSchema,
      {},
      tokens,
    );
  },

  identityInvestigation(
    tokens: SessionTokens,
    identityId: string,
  ): Promise<IdentityInvestigationView> {
    return request(
      `/api/v1/identities/${encodeURIComponent(identityId)}/investigation`,
      identityInvestigationViewSchema,
      {},
      tokens,
    );
  },

  identityTimeline(tokens: SessionTokens, identityId: string): Promise<TimelineResponse> {
    return request(
      `/api/v1/identities/${encodeURIComponent(identityId)}/timeline`,
      timelineResponseSchema,
      {},
      tokens,
    );
  },

  identityCorrelations(
    tokens: SessionTokens,
    identityId: string,
  ): Promise<CorrelationListResponse> {
    return request(
      `/api/v1/identities/${encodeURIComponent(identityId)}/correlations`,
      correlationListResponseSchema,
      {},
      tokens,
    );
  },

  assetInvestigation(tokens: SessionTokens, assetId: string): Promise<AssetInvestigationView> {
    return request(
      `/api/v1/assets/${encodeURIComponent(assetId)}/investigation`,
      assetInvestigationViewSchema,
      {},
      tokens,
    );
  },

  correlationGraph(
    tokens: SessionTokens,
    query: CorrelationGraphQuery = {},
  ): Promise<GraphResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    const values: Array<[string, string | null | undefined]> = [
      ['identity_id', query.identity_id],
      ['asset_id', query.asset_id],
      ['basis', query.basis],
      ['start', query.start],
      ['end', query.end],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(
      `/api/v1/correlations/graph?${params.toString()}`,
      graphResponseSchema,
      {},
      tokens,
    );
  },

  correlations(
    tokens: SessionTokens,
    query: CorrelationListQuery = {},
  ): Promise<CorrelationListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['identity_id', query.identity_id],
      ['asset_id', query.asset_id],
      ['basis', query.basis],
      ['rule_id', query.rule_id],
      ['start', query.start],
      ['end', query.end],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(
      `/api/v1/correlations?${params.toString()}`,
      correlationListResponseSchema,
      {},
      tokens,
    );
  },

  timeline(tokens: SessionTokens, query: TimelineQuery = {}): Promise<TimelineResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['identity_id', query.identity_id],
      ['asset_id', query.asset_id],
      ['start', query.start],
      ['end', query.end],
      ['display_timezone', query.display_timezone],
      ['severity', query.severity],
      ['search', query.search],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(`/api/v1/timeline?${params.toString()}`, timelineResponseSchema, {}, tokens);
  },

  investigations(
    tokens: SessionTokens,
    query: InvestigationRunQuery = {},
  ): Promise<InvestigationRunListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 50));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['subject_type', query.subject_type],
      ['subject_id', query.subject_id],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(
      `/api/v1/investigations?${params.toString()}`,
      investigationRunListResponseSchema,
      {},
      tokens,
    );
  },

  createInvestigation(
    tokens: SessionTokens,
    payload: InvestigationCreatePayload,
  ): Promise<InvestigationRunView> {
    return request(
      '/api/v1/investigations',
      investigationRunViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  investigationDetail(tokens: SessionTokens, runId: string): Promise<InvestigationRunView> {
    return request(
      `/api/v1/investigations/${encodeURIComponent(runId)}`,
      investigationRunViewSchema,
      {},
      tokens,
    );
  },

  incidents(tokens: SessionTokens, query: IncidentQuery = {}): Promise<IncidentListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['status', query.status],
      ['severity', query.severity],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(
      `/api/v1/incidents?${params.toString()}`,
      incidentListResponseSchema,
      {},
      tokens,
    );
  },

  createIncident(tokens: SessionTokens, payload: IncidentCreatePayload): Promise<IncidentView> {
    return request(
      '/api/v1/incidents',
      incidentViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  incidentDetail(tokens: SessionTokens, incidentId: string): Promise<IncidentView> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}`,
      incidentViewSchema,
      {},
      tokens,
    );
  },

  incidentNotes(tokens: SessionTokens, incidentId: string): Promise<IncidentNoteView[]> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/notes`,
      incidentNoteViewSchema.array(),
      {},
      tokens,
    );
  },

  addIncidentNote(
    tokens: SessionTokens,
    incidentId: string,
    payload: IncidentNotePayload,
  ): Promise<IncidentNoteView> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/notes`,
      incidentNoteViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  incidentEvents(tokens: SessionTokens, incidentId: string): Promise<IncidentEventView[]> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/events`,
      incidentEventViewSchema.array(),
      {},
      tokens,
    );
  },

  addIncidentEvent(
    tokens: SessionTokens,
    incidentId: string,
    payload: IncidentEventPayload,
  ): Promise<IncidentEventView> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/events`,
      incidentEventViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  transitionIncident(
    tokens: SessionTokens,
    incidentId: string,
    payload: IncidentTransitionPayload,
  ): Promise<IncidentView> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/transitions`,
      incidentViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  incidentTimeline(tokens: SessionTokens, incidentId: string): Promise<IncidentTimelineResponse> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/timeline`,
      incidentTimelineResponseSchema,
      {},
      tokens,
    );
  },

  incidentReport(tokens: SessionTokens, incidentId: string): Promise<IncidentReportView> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/report`,
      incidentReportViewSchema,
      {},
      tokens,
    );
  },

  incidentEvidence(tokens: SessionTokens, incidentId: string): Promise<EvidenceListResponse> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/evidence`,
      evidenceListResponseSchema,
      {},
      tokens,
    );
  },

  collectEventEvidence(
    tokens: SessionTokens,
    incidentId: string,
    normalizedEventId: string,
  ): Promise<EvidenceView> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/evidence/event?normalized_event_id=${encodeURIComponent(normalizedEventId)}`,
      evidenceViewSchema,
      { method: 'POST' },
      tokens,
    );
  },

  uploadEvidence(
    tokens: SessionTokens,
    incidentId: string,
    payload: EvidenceUploadPayload,
  ): Promise<EvidenceView> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/evidence`,
      evidenceViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  evidenceDetail(tokens: SessionTokens, evidenceId: string): Promise<EvidenceView> {
    return request(
      `/api/v1/evidence/${encodeURIComponent(evidenceId)}`,
      evidenceViewSchema,
      {},
      tokens,
    );
  },

  evidenceDownload(tokens: SessionTokens, evidenceId: string): Promise<EvidenceDownloadView> {
    return request(
      `/api/v1/evidence/${encodeURIComponent(evidenceId)}/download`,
      evidenceDownloadViewSchema,
      {},
      tokens,
    );
  },

  verifyEvidence(tokens: SessionTokens, evidenceId: string): Promise<EvidenceVerifyView> {
    return request(
      `/api/v1/evidence/${encodeURIComponent(evidenceId)}/verify`,
      evidenceVerifyViewSchema,
      { method: 'POST' },
      tokens,
    );
  },

  evidenceCustody(tokens: SessionTokens, evidenceId: string): Promise<EvidenceCustodyResponse> {
    return request(
      `/api/v1/evidence/${encodeURIComponent(evidenceId)}/custody`,
      evidenceCustodyResponseSchema,
      {},
      tokens,
    );
  },

  incidentInvestigations(
    tokens: SessionTokens,
    incidentId: string,
    query: { limit?: number; cursor?: string | null } = {},
  ): Promise<InvestigationRunListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    if (query.cursor) {
      params.set('cursor', query.cursor);
    }
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/investigations?${params.toString()}`,
      investigationRunListResponseSchema,
      {},
      tokens,
    );
  },

  createIncidentInvestigation(
    tokens: SessionTokens,
    incidentId: string,
    payload: Omit<InvestigationCreatePayload, 'incident_id'>,
  ): Promise<InvestigationRunView> {
    return request(
      `/api/v1/incidents/${encodeURIComponent(incidentId)}/investigations`,
      investigationRunViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  playbooks(tokens: SessionTokens): Promise<PlaybookListResponse> {
    return request('/api/v1/playbooks', playbookListResponseSchema, {}, tokens);
  },

  responseRequests(
    tokens: SessionTokens,
    query: ResponseRequestQuery = {},
  ): Promise<ResponseRequestListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    const values: Array<[string, string | null | undefined]> = [
      ['cursor', query.cursor],
      ['incident_id', query.incident_id],
    ];
    for (const [key, value] of values) {
      if (value) {
        params.set(key, value);
      }
    }
    return request(
      `/api/v1/response/requests?${params.toString()}`,
      responseRequestListResponseSchema,
      {},
      tokens,
    );
  },

  createResponseRequest(
    tokens: SessionTokens,
    payload: ResponseRequestPayload,
  ): Promise<ResponseApprovalView> {
    return request(
      '/api/v1/response/requests',
      responseApprovalViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  responseRequestDetail(tokens: SessionTokens, approvalId: string): Promise<ResponseApprovalView> {
    return request(
      `/api/v1/response/requests/${encodeURIComponent(approvalId)}`,
      responseApprovalViewSchema,
      {},
      tokens,
    );
  },

  decideResponseRequest(
    tokens: SessionTokens,
    approvalId: string,
    payload: ResponseDecisionPayload,
  ): Promise<ResponseApprovalView> {
    return request(
      `/api/v1/response/requests/${encodeURIComponent(approvalId)}/decision`,
      responseApprovalViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  executeResponse(tokens: SessionTokens, approvalId: string): Promise<ResponseExecutionView> {
    return request(
      `/api/v1/response/requests/${encodeURIComponent(approvalId)}/execute`,
      responseExecutionViewSchema,
      { method: 'POST' },
      tokens,
    );
  },

  responseExecutionDetail(
    tokens: SessionTokens,
    executionId: string,
  ): Promise<ResponseExecutionView> {
    return request(
      `/api/v1/response/executions/${encodeURIComponent(executionId)}`,
      responseExecutionViewSchema,
      {},
      tokens,
    );
  },

  modelConfigurations(tokens: SessionTokens): Promise<ModelConfigurationListResponse> {
    return request(
      '/api/v1/model-configurations',
      modelConfigurationListResponseSchema,
      {},
      tokens,
    );
  },

  updateModelConfiguration(
    tokens: SessionTokens,
    configurationId: string,
    payload: ModelConfigurationUpdatePayload,
  ): Promise<ModelConfigurationView> {
    return request(
      `/api/v1/model-configurations/${encodeURIComponent(configurationId)}`,
      modelConfigurationViewSchema,
      { method: 'PUT', body: JSON.stringify(payload) },
      tokens,
    );
  },

  intelStatus(tokens: SessionTokens): Promise<IntelStatusResponse> {
    return request('/api/v1/intel/status', intelStatusResponseSchema, {}, tokens);
  },

  enrichIndicator(
    tokens: SessionTokens,
    payload: IntelEnrichPayload,
  ): Promise<IntelEnrichResponse> {
    return request(
      '/api/v1/intel/enrich',
      intelEnrichResponseSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  intelIndicators(
    tokens: SessionTokens,
    query: IntelIndicatorQuery = {},
  ): Promise<IntelIndicatorListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    if (query.cursor) {
      params.set('cursor', query.cursor);
    }
    return request(
      `/api/v1/intel/indicators?${params.toString()}`,
      intelIndicatorListResponseSchema,
      {},
      tokens,
    );
  },

  intelIndicatorDetail(
    tokens: SessionTokens,
    indicatorId: string,
  ): Promise<IntelIndicatorDetailResponse> {
    return request(
      `/api/v1/intel/indicators/${encodeURIComponent(indicatorId)}`,
      intelIndicatorDetailResponseSchema,
      {},
      tokens,
    );
  },

  detectionWorkbench(tokens: SessionTokens): Promise<DetectionWorkbenchResponse> {
    return request('/api/v1/detection-workbench', detectionWorkbenchResponseSchema, {}, tokens);
  },

  feedbackReviews(
    tokens: SessionTokens,
    query: FeedbackReviewQuery = {},
  ): Promise<FeedbackReviewListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    if (query.cursor) {
      params.set('cursor', query.cursor);
    }
    return request(
      `/api/v1/detection-feedback/reviews?${params.toString()}`,
      feedbackReviewListResponseSchema,
      {},
      tokens,
    );
  },

  reviewFeedback(
    tokens: SessionTokens,
    feedbackId: string,
    payload: FeedbackReviewPayload,
  ): Promise<FeedbackReviewView> {
    return request(
      `/api/v1/detection-feedback/${encodeURIComponent(feedbackId)}/review`,
      feedbackReviewViewSchema,
      { method: 'POST', body: JSON.stringify(payload) },
      tokens,
    );
  },

  runQualityCheck(tokens: SessionTokens, runId: string): Promise<QualityCheckResultView> {
    return request(
      `/api/v1/investigations/${encodeURIComponent(runId)}/quality-checks`,
      qualityCheckResultViewSchema,
      { method: 'POST' },
      tokens,
    );
  },

  qualityChecks(
    tokens: SessionTokens,
    runId: string,
    query: QualityCheckQuery = {},
  ): Promise<QualityCheckListResponse> {
    const params = new URLSearchParams();
    params.set('limit', String(query.limit ?? 100));
    if (query.cursor) {
      params.set('cursor', query.cursor);
    }
    return request(
      `/api/v1/investigations/${encodeURIComponent(runId)}/quality-checks?${params.toString()}`,
      qualityCheckListResponseSchema,
      {},
      tokens,
    );
  },
};
