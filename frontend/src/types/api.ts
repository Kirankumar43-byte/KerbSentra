import { z } from 'zod';

export const healthResponseSchema = z.object({
  status: z.literal('ok'),
  service: z.string(),
  version: z.string(),
});
export type HealthResponse = z.infer<typeof healthResponseSchema>;

export const readyResponseSchema = z.object({
  status: z.enum(['ready', 'not_ready']),
  checks: z.record(z.string(), z.string()),
});
export type ReadyResponse = z.infer<typeof readyResponseSchema>;

export const mfaMethodSchema = z.enum(['totp', 'recovery_code', 'recovery']);
export type MfaMethod = z.infer<typeof mfaMethodSchema>;

export const mfaStatusSchema = z.object({
  enabled: z.boolean(),
  required: z.boolean(),
  pending: z.boolean(),
  recovery_codes_remaining: z.number().int(),
});
export type MfaStatus = z.infer<typeof mfaStatusSchema>;

export const mfaChallengeResponseSchema = z.object({
  mfa_required: z.literal(true),
  challenge_token: z.string(),
  expires_at: z.string(),
  allowed_methods: z.array(mfaMethodSchema),
});
export type MfaChallengeResponse = z.infer<typeof mfaChallengeResponseSchema>;

export const mfaEnrollResponseSchema = z.object({
  method: z.literal('totp').default('totp'),
  secret: z.string(),
  uri: z.string(),
  recovery_codes: z.array(z.string()),
  status: z.literal('pending'),
});
export type MfaEnrollResponse = z.infer<typeof mfaEnrollResponseSchema>;

export const mfaActivationResponseSchema = z.object({
  enabled: z.literal(true),
  required: z.boolean(),
  pending: z.literal(false),
});
export type MfaActivationResponse = z.infer<typeof mfaActivationResponseSchema>;

export const mfaDisableResponseSchema = z.object({
  enabled: z.literal(false),
  disabled: z.literal(true),
});
export type MfaDisableResponse = z.infer<typeof mfaDisableResponseSchema>;

export const mfaStatusResultSchema = z.union([
  mfaActivationResponseSchema,
  mfaDisableResponseSchema,
]);
export type MfaStatusResult = z.infer<typeof mfaStatusResultSchema>;

export const mfaRecoveryRegenerateResponseSchema = z.object({
  recovery_codes: z.array(z.string()),
  recovery_codes_remaining: z.number().int().default(0),
});
export type MfaRecoveryRegenerateResponse = z.infer<typeof mfaRecoveryRegenerateResponseSchema>;

export const mfaAdminResetResponseSchema = z.object({
  user_id: z.string(),
  enabled: z.boolean(),
  required: z.boolean(),
  pending: z.boolean(),
  recovery_codes_remaining: z.number().int(),
  revoked_sessions: z.number().int(),
});
export type MfaAdminResetResponse = z.infer<typeof mfaAdminResetResponseSchema>;

export interface MfaEnrollPayload {
  password?: string;
}

export interface MfaChallengePayload {
  challenge_token: string;
  code?: string;
  recovery_code?: string;
}

export interface MfaDisablePayload {
  password: string;
  code?: string;
  recovery_code?: string;
}

export interface MfaResetPayload {
  reason: string;
  require_mfa?: boolean;
}

export const userViewSchema = z.object({
  id: z.string(),
  email: z.string(),
  display_name: z.string(),
  mfa_enabled: z.boolean(),
  mfa_required: z.boolean().default(false),
  roles: z.array(z.string()),
  permissions: z.array(z.string()),
});
export type UserView = z.infer<typeof userViewSchema>;

export const tokenResponseSchema = z.object({
  access_token: z.string(),
  token_type: z.literal('bearer'),
  expires_in: z.number().int(),
  csrf_token: z.string(),
  user: userViewSchema,
});
export type TokenResponse = z.infer<typeof tokenResponseSchema>;

export const loginResultSchema = z.union([tokenResponseSchema, mfaChallengeResponseSchema]);
export type LoginResult = z.infer<typeof loginResultSchema>;

export function isMfaChallengeResult(result: LoginResult): result is MfaChallengeResponse {
  return 'mfa_required' in result && result.mfa_required === true;
}

export const messageResponseSchema = z.object({
  status: z.string(),
  message: z.string(),
});

export const userAdminViewSchema = z.object({
  id: z.string(),
  email: z.string(),
  display_name: z.string(),
  mfa_enabled: z.boolean(),
  mfa_required: z.boolean().default(false),
  disabled_at: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  roles: z.array(z.string()),
});
export type UserAdminView = z.infer<typeof userAdminViewSchema>;

export const sessionViewSchema = z.object({
  id: z.string(),
  user_id: z.string(),
  family_id: z.string(),
  ip_address: z.string().nullable(),
  user_agent: z.string().nullable(),
  created_at: z.string(),
  expires_at: z.string(),
  revoked_at: z.string().nullable(),
  reuse_detected_at: z.string().nullable(),
  last_used_at: z.string().nullable(),
});
export type SessionView = z.infer<typeof sessionViewSchema>;

export const auditLogViewSchema = z.object({
  id: z.string(),
  actor_user_id: z.string().nullable(),
  actor_type: z.string(),
  action: z.string(),
  target_type: z.string().nullable(),
  target_id: z.string().nullable(),
  source_ip: z.string().nullable(),
  request_id: z.string().nullable(),
  context: z.record(z.string(), z.unknown()),
  created_at: z.string(),
});
export type AuditLogView = z.infer<typeof auditLogViewSchema>;

export const apiErrorPayloadSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    request_id: z.string().optional(),
    details: z
      .array(
        z.object({
          location: z.string().optional(),
          message: z.string().optional(),
          type: z.string().optional(),
        }),
      )
      .optional(),
  }),
});

export const normalizedEventViewSchema = z.object({
  id: z.string(),
  raw_event_id: z.string(),
  event_source_id: z.string(),
  source_name: z.string(),
  source_type: z.enum(['windows_event_log', 'sysmon', 'wazuh']),
  data_class: z.enum(['lab_live', 'synthetic_fixture', 'demo']),
  occurred_at: z.string(),
  ingested_at: z.string(),
  clock_skew_seconds: z.number().nullable(),
  provider: z.string(),
  event_code: z.string(),
  action: z.string(),
  outcome: z.enum(['success', 'failure', 'unknown']),
  identity_name: z.string().nullable(),
  target_identity_name: z.string().nullable(),
  asset_name: z.string().nullable(),
  source_ip: z.string().nullable(),
  session_ref: z.string().nullable(),
  mitre_technique: z.string().nullable(),
  attributes: z.record(z.string(), z.unknown()),
});
export type NormalizedEventView = z.infer<typeof normalizedEventViewSchema>;

export const rawEventReferenceSchema = z.object({
  id: z.string(),
  event_source_id: z.string(),
  parse_status: z.enum(['accepted', 'duplicate', 'malformed']),
  payload_sha256: z.string(),
  received_at: z.string(),
  source_timestamp: z.string().nullable(),
});

export const rawEventViewSchema = rawEventReferenceSchema.extend({
  data_class: z.enum(['lab_live', 'synthetic_fixture', 'demo']),
  payload: z.record(z.string(), z.unknown()),
});
export type RawEventView = z.infer<typeof rawEventViewSchema>;

export const eventDetailViewSchema = z.object({
  event: normalizedEventViewSchema,
  raw_event: rawEventReferenceSchema,
});
export type EventDetailView = z.infer<typeof eventDetailViewSchema>;

export const eventListResponseSchema = z.object({
  items: z.array(normalizedEventViewSchema),
  next_cursor: z.string().nullable(),
});
export type EventListResponse = z.infer<typeof eventListResponseSchema>;

export const telemetrySourceHealthViewSchema = z.object({
  id: z.string(),
  event_source_id: z.string(),
  source_name: z.string(),
  source_type: z.enum(['windows_event_log', 'sysmon', 'wazuh']),
  data_class: z.enum(['lab_live', 'synthetic_fixture', 'demo']),
  checked_at: z.string(),
  status: z.enum(['active', 'degraded', 'no_data']),
  last_event_at: z.string().nullable(),
  lag_seconds: z.number().nullable(),
  clock_skew_seconds: z.number().nullable(),
  events_received: z.number().int(),
  detail: z.record(z.string(), z.unknown()),
});
export type TelemetrySourceHealthView = z.infer<typeof telemetrySourceHealthViewSchema>;

export const telemetryHealthResponseSchema = z.object({
  sources: z.array(telemetrySourceHealthViewSchema),
  search: z.object({ status: z.literal('disabled'), detail: z.string() }),
  limitations: z.array(z.string()),
});
export type TelemetryHealthResponse = z.infer<typeof telemetryHealthResponseSchema>;

export const telemetryGapViewSchema = z.object({
  gap_type: z.enum(['no_data', 'degraded', 'stale', 'no_source_configured']),
  source_name: z.string().nullable(),
  source_type: z.enum(['windows_event_log', 'sysmon', 'wazuh']),
  detail: z.string(),
  observed_at: z.string().nullable(),
});

export const telemetryGapsResponseSchema = z.object({
  gaps: z.array(telemetryGapViewSchema),
  limitations: z.array(z.string()),
});
export type TelemetryGapsResponse = z.infer<typeof telemetryGapsResponseSchema>;

export interface LoginPayload {
  email: string;
  password: string;
}

export interface EventQuery {
  limit?: number;
  cursor?: string | null;
  start?: string;
  end?: string;
  sourceType?: string;
  sourceName?: string;
  eventCode?: string;
  outcome?: string;
  dataClass?: string;
  identityName?: string;
  assetName?: string;
  sourceIp?: string;
}

export const severitySchema = z.enum(['low', 'medium', 'high', 'critical']);
export type Severity = z.infer<typeof severitySchema>;

export const ruleStatusSchema = z.enum(['draft', 'active', 'disabled']);
export type RuleStatus = z.infer<typeof ruleStatusSchema>;

export const alertStatusSchema = z.enum(['new', 'investigating', 'resolved', 'false_positive']);
export type AlertStatus = z.infer<typeof alertStatusSchema>;

export const feedbackLabelSchema = z.enum([
  'true_positive',
  'false_positive',
  'benign_true_positive',
  'uncategorized',
]);
export type FeedbackLabel = z.infer<typeof feedbackLabelSchema>;

export const testKindSchema = z.enum([
  'positive',
  'negative',
  'boundary',
  'duplicate',
  'out_of_order',
  'missing_field',
  'malformed',
  'timezone',
  'clock_skew',
]);
export type TestKind = z.infer<typeof testKindSchema>;

export const detectionResultSchema = z.enum(['matched', 'no_match', 'not_evaluable', 'suppressed']);
export type DetectionResult = z.infer<typeof detectionResultSchema>;

export const mitreTechniqueViewSchema = z.object({
  id: z.string(),
  name: z.string(),
});
export type MitreTechniqueView = z.infer<typeof mitreTechniqueViewSchema>;

export const detectionTestViewSchema = z.object({
  id: z.string(),
  version_id: z.string(),
  name: z.string(),
  kind: testKindSchema,
  fixture_name: z.string(),
  expected: z.record(z.string(), z.unknown()),
});
export type DetectionTestView = z.infer<typeof detectionTestViewSchema>;

export const detectionVersionViewSchema = z.object({
  id: z.string(),
  rule_id: z.string(),
  version: z.string(),
  severity: severitySchema,
  rationale: z.string(),
  false_positive_notes: z.string(),
  source_type: z.enum(['native', 'sigma']),
  definition: z.record(z.string(), z.unknown()),
  sigma_source: z.string().nullable(),
  sigma_sha256: z.string().nullable(),
  provenance: z.record(z.string(), z.unknown()),
  mitre_techniques: z.array(mitreTechniqueViewSchema),
  enabled: z.boolean(),
  published_at: z.string().nullable(),
  created_at: z.string(),
  tests: z.array(detectionTestViewSchema),
});
export type DetectionVersionView = z.infer<typeof detectionVersionViewSchema>;

export const detectionRuleViewSchema = z.object({
  id: z.string(),
  key: z.string(),
  title: z.string(),
  description: z.string(),
  status: ruleStatusSchema,
  created_at: z.string(),
  updated_at: z.string(),
  versions: z.array(detectionVersionViewSchema),
  latest_version: detectionVersionViewSchema.nullable(),
});
export type DetectionRuleView = z.infer<typeof detectionRuleViewSchema>;

export const ruleListResponseSchema = z.object({
  items: z.array(detectionRuleViewSchema),
});
export type RuleListResponse = z.infer<typeof ruleListResponseSchema>;

export const validationResponseSchema = z.object({
  valid: z.boolean(),
  errors: z.array(z.string()),
});
export type ValidationResponse = z.infer<typeof validationResponseSchema>;

export const ruleTestRunViewSchema = z.object({
  test_id: z.string(),
  name: z.string(),
  kind: testKindSchema,
  passed: z.boolean(),
  result: detectionResultSchema,
  reason: z.string().nullable(),
  alert_count: z.number().int(),
});
export type RuleTestRunView = z.infer<typeof ruleTestRunViewSchema>;

export const ruleTestRunResponseSchema = z.object({
  rule_id: z.string(),
  results: z.array(ruleTestRunViewSchema),
});
export type RuleTestRunResponse = z.infer<typeof ruleTestRunResponseSchema>;

export const replayRuleResultSchema = z.object({
  rule_key: z.string(),
  version: z.string(),
  result: detectionResultSchema,
  reason: z.string().nullable(),
  event_count: z.number().int(),
  match_count: z.number().int(),
  evidence_count: z.number().int(),
  alerts_created: z.number().int(),
  alerts_suppressed: z.number().int(),
});
export type ReplayRuleResult = z.infer<typeof replayRuleResultSchema>;

export const replayResponseSchema = z.object({
  replay_id: z.string(),
  start: z.string(),
  end: z.string(),
  events_evaluated: z.number().int(),
  rules_evaluated: z.number().int(),
  alerts_created: z.number().int(),
  alerts_suppressed: z.number().int(),
  results: z.array(replayRuleResultSchema),
});
export type ReplayResponse = z.infer<typeof replayResponseSchema>;

export const evidenceEventViewSchema = z.object({
  id: z.string(),
  occurred_at: z.string(),
  provider: z.string(),
  event_code: z.string(),
  action: z.string(),
  outcome: z.enum(['success', 'failure', 'unknown']),
  identity_name: z.string().nullable(),
  target_identity_name: z.string().nullable(),
  asset_name: z.string().nullable(),
  source_ip: z.string().nullable(),
  attributes: z.record(z.string(), z.unknown()),
});
export type EvidenceEventView = z.infer<typeof evidenceEventViewSchema>;

export const alertEvidenceViewSchema = z.object({
  id: z.string(),
  normalized_event_id: z.string(),
  role: z.string(),
  summary: z.record(z.string(), z.unknown()),
  event: evidenceEventViewSchema,
});
export type AlertEvidenceView = z.infer<typeof alertEvidenceViewSchema>;

export const alertNoteViewSchema = z.object({
  id: z.string(),
  alert_id: z.string(),
  author_id: z.string().nullable(),
  note: z.string(),
  created_at: z.string(),
});
export type AlertNoteView = z.infer<typeof alertNoteViewSchema>;

export const alertFeedbackViewSchema = z.object({
  id: z.string(),
  alert_id: z.string(),
  analyst_id: z.string().nullable(),
  label: feedbackLabelSchema,
  reason: z.string().nullable(),
  created_at: z.string(),
});
export type AlertFeedbackView = z.infer<typeof alertFeedbackViewSchema>;

export const alertViewSchema = z.object({
  id: z.string(),
  rule_id: z.string(),
  detection_version_id: z.string(),
  dedupe_key: z.string(),
  group_key: z.string().nullable(),
  severity: severitySchema,
  status: alertStatusSchema,
  assigned_to: z.string().nullable(),
  title: z.string(),
  description: z.string(),
  identity_name: z.string().nullable(),
  target_identity_name: z.string().nullable(),
  asset_name: z.string().nullable(),
  source_ip: z.string().nullable(),
  occurred_at: z.string(),
  detected_at: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  mitre_techniques: z.array(mitreTechniqueViewSchema),
  detail: z.record(z.string(), z.unknown()),
  rule_key: z.string(),
  rule_version: z.string(),
  evidence: z.array(alertEvidenceViewSchema),
  notes: z.array(alertNoteViewSchema),
  feedback: z.array(alertFeedbackViewSchema),
});
export type AlertView = z.infer<typeof alertViewSchema>;

export const alertListResponseSchema = z.object({
  items: z.array(alertViewSchema),
  next_cursor: z.string().nullable(),
});
export type AlertListResponse = z.infer<typeof alertListResponseSchema>;

export const coverageCategorySchema = z.enum([
  'covered',
  'partial',
  'untested',
  'missing_telemetry',
]);
export type CoverageCategory = z.infer<typeof coverageCategorySchema>;

export const coverageRuleViewSchema = z.object({
  rule_id: z.string(),
  rule_key: z.string(),
  version_id: z.string().nullable().default(null),
  version: z.string().nullable().default(null),
  category: coverageCategorySchema,
  reason_code: z.string(),
  reason: z.string(),
  evidence_refs: z.array(z.string()).default([]),
});
export type CoverageRuleView = z.infer<typeof coverageRuleViewSchema>;

export const coverageResponseSchema = z.object({
  rules: z.number().int(),
  active_rules: z.number().int(),
  enabled_versions: z.number().int(),
  rule_tests: z.number().int(),
  mapped_rules: z.number().int(),
  unmapped_rules: z.number().int(),
  by_severity: z.record(z.string(), z.number().int()),
  techniques: z.array(mitreTechniqueViewSchema),
  categories: z.record(z.string(), z.number().int()).default({}),
  coverage_rules: z.array(coverageRuleViewSchema).default([]),
  method_version: z.string().default('phase10-coverage-v1'),
  limitations: z.array(z.string()),
});
export type CoverageResponse = z.infer<typeof coverageResponseSchema>;

export interface MitreTechniqueInput {
  id: string;
  name: string;
}

export interface RuleValidationPayload {
  source_type: 'native';
  definition: Record<string, unknown>;
  mitre_techniques: MitreTechniqueInput[];
}

export interface RuleCreatePayload {
  key: string;
  title: string;
  description: string;
  severity: Severity;
  rationale: string;
  false_positive_notes: string;
  source_type: 'native';
  definition: Record<string, unknown>;
  mitre_techniques: MitreTechniqueInput[];
  enabled: boolean;
}

export interface RuleVersionCreatePayload {
  version: string;
  severity: Severity;
  rationale: string;
  false_positive_notes: string;
  source_type: 'native';
  definition: Record<string, unknown>;
  mitre_techniques: MitreTechniqueInput[];
  enabled: boolean;
}

export interface SigmaImportPayload {
  key: string;
  sigma_source: string;
  enabled: boolean;
}

export interface RuleUpdatePayload {
  status: RuleStatus;
}

export interface ReplayPayload {
  start?: string;
  end?: string;
  limit?: number;
}

export interface AlertQuery {
  limit?: number;
  cursor?: string | null;
  status?: string;
  severity?: string;
  ruleKey?: string;
  identityName?: string;
  assetName?: string;
}

export interface AlertUpdatePayload {
  status?: AlertStatus;
  assigned_to?: string;
}

export interface AlertFeedbackPayload {
  label: FeedbackLabel;
  reason?: string;
}

export interface AlertNotePayload {
  note: string;
}

export const integrationKindSchema = z.enum(['wazuh', 'directory']);
export type IntegrationKind = z.infer<typeof integrationKindSchema>;

export const integrationModeSchema = z.enum(['fixture', 'live', 'disabled', 'blocked']);
export type IntegrationMode = z.infer<typeof integrationModeSchema>;

export const integrationStatusSchema = z.enum([
  'connected',
  'degraded',
  'disconnected',
  'blocked',
  'not_configured',
  'fixture',
]);
export type IntegrationStatus = z.infer<typeof integrationStatusSchema>;

export const integrationStatusViewSchema = z.object({
  id: z.string(),
  name: z.string(),
  kind: integrationKindSchema,
  mode: integrationModeSchema,
  status: integrationStatusSchema,
  endpoint: z.string().nullable(),
  secret_ref: z.string().nullable(),
  api_version: z.string().nullable(),
  validation_status: z.string().nullable(),
  last_validated_at: z.string().nullable(),
  last_sync_at: z.string().nullable(),
  last_success_at: z.string().nullable(),
  last_error_at: z.string().nullable(),
  last_error_code: z.string().nullable(),
  last_error_detail: z.string().nullable(),
  counts: z.record(z.string(), z.unknown()),
  detail: z.record(z.string(), z.unknown()),
});
export type IntegrationStatusView = z.infer<typeof integrationStatusViewSchema>;

export const integrationStatusListResponseSchema = z.object({
  items: z.array(integrationStatusViewSchema),
  limitations: z.array(z.string()),
});
export type IntegrationStatusListResponse = z.infer<typeof integrationStatusListResponseSchema>;

export const integrationOperationResultSchema = z.object({
  kind: integrationKindSchema,
  mode: integrationModeSchema,
  status: integrationStatusSchema,
  detail: z.record(z.string(), z.unknown()),
  counts: z.record(z.string(), z.number().int()),
});
export type IntegrationOperationResult = z.infer<typeof integrationOperationResultSchema>;

export const fixtureIngestResultSchema = z.object({
  source_id: z.string(),
  source_name: z.string(),
  source_type: z.literal('wazuh'),
  data_class: z.literal('synthetic_fixture'),
  received: z.number().int(),
  accepted: z.number().int(),
  duplicate: z.number().int(),
  malformed: z.number().int(),
  limitations: z.array(z.string()),
});
export type FixtureIngestResult = z.infer<typeof fixtureIngestResultSchema>;

export const entitySourceSchema = z.enum([
  'active_directory',
  'windows_event',
  'sysmon',
  'wazuh',
  'event_observation',
]);
export const identityKindSchema = z.enum([
  'user',
  'privileged_user',
  'service_account',
  'computer',
  'decoy',
]);
export const assetTypeSchema = z.enum(['workstation', 'server', 'domain_controller', 'unknown']);
export const criticalitySchema = z.enum(['unknown', 'low', 'medium', 'high', 'critical']);
export const dataClassSchema = z.enum(['lab_live', 'synthetic_fixture', 'demo']);

export const identityViewSchema = z.object({
  id: z.string(),
  source: entitySourceSchema,
  kind: identityKindSchema,
  object_guid: z.string().nullable(),
  normalized_name: z.string(),
  sam_account_name: z.string().nullable(),
  user_principal_name: z.string().nullable(),
  sid: z.string().nullable(),
  display_name: z.string().nullable(),
  email: z.string().nullable(),
  enabled: z.boolean().nullable(),
  privilege_tier: z.string().nullable(),
  last_logon_at: z.string().nullable(),
  password_last_set_at: z.string().nullable(),
  when_created: z.string().nullable(),
  data_class: dataClassSchema,
  directory_synced: z.boolean(),
  last_seen_at: z.string().nullable(),
  observation_count: z.number().int(),
});
export type IdentityView = z.infer<typeof identityViewSchema>;

export const identityListResponseSchema = z.object({
  items: z.array(identityViewSchema),
  next_cursor: z.string().nullable(),
});
export type IdentityListResponse = z.infer<typeof identityListResponseSchema>;

export const assetViewSchema = z.object({
  id: z.string(),
  source: entitySourceSchema,
  asset_type: assetTypeSchema,
  object_guid: z.string().nullable(),
  normalized_name: z.string(),
  hostname: z.string().nullable(),
  fqdn: z.string().nullable(),
  ip_addresses: z.array(z.string()),
  operating_system: z.string().nullable(),
  domain: z.string().nullable(),
  criticality: criticalitySchema,
  data_class: dataClassSchema,
  directory_synced: z.boolean(),
  last_seen_at: z.string().nullable(),
  observation_count: z.number().int(),
});
export type AssetView = z.infer<typeof assetViewSchema>;

export const assetListResponseSchema = z.object({
  items: z.array(assetViewSchema),
  next_cursor: z.string().nullable(),
});
export type AssetListResponse = z.infer<typeof assetListResponseSchema>;

export const windowsEndpointViewSchema = z.object({
  asset_id: z.string(),
  hostname: z.string(),
  source: entitySourceSchema,
  data_class: dataClassSchema,
  last_event_at: z.string().nullable(),
  event_count: z.number().int(),
  telemetry_status: z.string().nullable(),
});
export type WindowsEndpointView = z.infer<typeof windowsEndpointViewSchema>;

export const windowsEndpointsResponseSchema = z.object({
  items: z.array(windowsEndpointViewSchema),
  limitations: z.array(z.string()),
});
export type WindowsEndpointsResponse = z.infer<typeof windowsEndpointsResponseSchema>;

export const labSourceTypeSchema = z.enum(['windows_event_log', 'sysmon', 'wazuh']);
export type LabSourceType = z.infer<typeof labSourceTypeSchema>;

export const labScopeSchema = z.object({
  domains: z.array(z.string()),
  hosts: z.array(z.string()),
  source_types: z.array(labSourceTypeSchema),
});
export type LabScope = z.infer<typeof labScopeSchema>;

export const labAuthorizationStatusSchema = z.enum(['active', 'expired', 'revoked']);
export type LabAuthorizationStatus = z.infer<typeof labAuthorizationStatusSchema>;

export const labAuthorizationViewSchema = z.object({
  id: z.string(),
  lab_name: z.string(),
  status: labAuthorizationStatusSchema,
  scope: labScopeSchema,
  authorized_by: z.string(),
  approved_by_user_id: z.string().nullable(),
  starts_at: z.string(),
  expires_at: z.string(),
  revoked_at: z.string().nullable(),
  notes: z.string().nullable(),
  created_at: z.string(),
  is_current: z.boolean(),
});
export type LabAuthorizationView = z.infer<typeof labAuthorizationViewSchema>;

export const labAuthorizationListResponseSchema = z.object({
  items: z.array(labAuthorizationViewSchema),
});
export type LabAuthorizationListResponse = z.infer<typeof labAuthorizationListResponseSchema>;

export const labStatusViewSchema = z.object({
  current_authorization: labAuthorizationViewSchema.nullable(),
  lab_live_ingestion_allowed: z.boolean(),
  limitations: z.array(z.string()),
});
export type LabStatusView = z.infer<typeof labStatusViewSchema>;

export interface IntegrationOperationPayload {
  kind: IntegrationKind;
}

export interface FixtureIngestPayload {
  source_name: string;
}

export interface IdentityQuery {
  limit?: number;
  cursor?: string | null;
  source?: string;
  kind?: string;
}

export interface AssetQuery {
  limit?: number;
  cursor?: string | null;
  source?: string;
  assetType?: string;
}

export interface LabAuthorizationPayload {
  lab_name: string;
  scope: LabScope;
  authorized_by: string;
  starts_at: string;
  expires_at: string;
  notes?: string | null;
}

export const riskCategorySchema = z.enum(['Low', 'Guarded', 'Elevated', 'High', 'Critical']);
export type RiskCategory = z.infer<typeof riskCategorySchema>;

export const riskStatusSchema = z.enum([
  'observed',
  'potential',
  'unknown',
  'insufficient_telemetry',
]);
export type RiskStatus = z.infer<typeof riskStatusSchema>;

export const sufficiencySchema = z.enum(['insufficient', 'limited', 'moderate', 'strong']);
export type Sufficiency = z.infer<typeof sufficiencySchema>;

export const baselineSufficiencySchema = z.enum(['insufficient', 'sufficient']);
export type BaselineSufficiency = z.infer<typeof baselineSufficiencySchema>;

export const evidenceTypeSchema = z.enum([
  'event',
  'alert',
  'identity',
  'asset',
  'correlation',
  'privilege_observation',
]);
export type EvidenceType = z.infer<typeof evidenceTypeSchema>;

export const graphBasisSchema = z.enum(['observed', 'inferred']);
export type GraphBasis = z.infer<typeof graphBasisSchema>;

export const strengthSchema = z.enum(['low', 'moderate', 'high']);
export type Strength = z.infer<typeof strengthSchema>;

export const nodeTypeSchema = z.enum([
  'identity',
  'asset',
  'alert',
  'event',
  'privilege_observation',
]);
export type NodeType = z.infer<typeof nodeTypeSchema>;

export const evidenceRefSchema = z.object({
  type: evidenceTypeSchema,
  id: z.string(),
});
export type EvidenceRef = z.infer<typeof evidenceRefSchema>;

export const riskIndicatorViewSchema = z.object({
  key: z.string(),
  label: z.string(),
  contribution: z.number().int(),
  reason: z.string(),
  evidence: z.array(evidenceRefSchema).default([]),
  observation_kind: z.enum(['observed', 'potential']),
});
export type RiskIndicatorView = z.infer<typeof riskIndicatorViewSchema>;

export const riskSnapshotViewSchema = z.object({
  id: z.string(),
  score: z.number().int(),
  category: riskCategorySchema,
  status: riskStatusSchema,
  sufficiency: sufficiencySchema,
  calculation_version: z.string(),
  config_hash: z.string(),
  window_start: z.string().nullable(),
  window_end: z.string().nullable(),
  evidence_count: z.number().int(),
  calculated_at: z.string(),
  indicators: z.array(riskIndicatorViewSchema).default([]),
});
export type RiskSnapshotView = z.infer<typeof riskSnapshotViewSchema>;

export const riskOverviewItemSchema = z.object({
  identity_id: z.string(),
  identity_name: z.string(),
  data_class: z.string(),
  score: z.number().int(),
  category: riskCategorySchema,
  status: riskStatusSchema,
  sufficiency: sufficiencySchema,
  calculated_at: z.string().nullable(),
  top_indicators: z.array(z.string()).default([]),
});
export type RiskOverviewItem = z.infer<typeof riskOverviewItemSchema>;

export const riskOverviewResponseSchema = z.object({
  items: z.array(riskOverviewItemSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type RiskOverviewResponse = z.infer<typeof riskOverviewResponseSchema>;

export const identityRiskProfileViewSchema = z.object({
  identity_id: z.string(),
  identity_source: z.string(),
  display_name: z.string(),
  account_name: z.string(),
  privileged_status: z.enum(['verified', 'unknown']),
  associated_assets: z.array(z.string()).default([]),
  related_alert_count: z.number().int(),
  related_event_count: z.number().int(),
  current_score: z.number().int(),
  current_category: riskCategorySchema,
  risk_status: riskStatusSchema,
  sufficiency: sufficiencySchema,
  calculation_version: z.string(),
  config_hash: z.string(),
  last_calculated_at: z.string().nullable(),
  last_activity_at: z.string().nullable(),
  data_class: z.string(),
  data_source: z.string(),
  indicators: z.array(riskIndicatorViewSchema).default([]),
  history: z.array(riskSnapshotViewSchema).default([]),
  evidence: z.array(evidenceRefSchema).default([]),
  limitations: z.array(z.string()).default([]),
});
export type IdentityRiskProfileView = z.infer<typeof identityRiskProfileViewSchema>;

export const correlationEvidenceViewSchema = z.object({
  record_type: z.string(),
  record_id: z.string(),
  role: z.string(),
  summary: z.record(z.string(), z.unknown()).default({}),
});
export type CorrelationEvidenceView = z.infer<typeof correlationEvidenceViewSchema>;

export const correlationViewSchema = z.object({
  id: z.string(),
  rule_id: z.string(),
  rule_version: z.string(),
  basis: graphBasisSchema,
  strength: strengthSchema,
  identity_id: z.string().nullable(),
  target_identity_id: z.string().nullable(),
  asset_id: z.string().nullable(),
  window_start: z.string(),
  window_end: z.string(),
  identifiers: z.record(z.string(), z.unknown()).default({}),
  summary: z.string(),
  evidence_count: z.number().int(),
  data_class: z.string(),
  created_at: z.string(),
  evidence: z.array(correlationEvidenceViewSchema).default([]),
});
export type CorrelationView = z.infer<typeof correlationViewSchema>;

export const correlationListResponseSchema = z.object({
  items: z.array(correlationViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type CorrelationListResponse = z.infer<typeof correlationListResponseSchema>;

export const graphNodeViewSchema = z.object({
  id: z.string(),
  type: nodeTypeSchema,
  label: z.string(),
  risk_category: riskCategorySchema.nullable().default(null),
  data_class: z.string(),
  details: z.record(z.string(), z.unknown()).default({}),
});
export type GraphNodeView = z.infer<typeof graphNodeViewSchema>;

export const graphEdgeViewSchema = z.object({
  id: z.string(),
  source: z.string(),
  target: z.string(),
  label: z.string(),
  basis: graphBasisSchema,
  strength: strengthSchema,
  rule_id: z.string(),
  correlation_id: z.string(),
  evidence_count: z.number().int(),
  window_start: z.string(),
  window_end: z.string(),
});
export type GraphEdgeView = z.infer<typeof graphEdgeViewSchema>;

export const graphResponseSchema = z.object({
  nodes: z.array(graphNodeViewSchema),
  edges: z.array(graphEdgeViewSchema),
  limitations: z.array(z.string()).default([]),
});
export type GraphResponse = z.infer<typeof graphResponseSchema>;

export const timelineEntryViewSchema = z.object({
  method_version: z.string(),
  source_event_id: z.string(),
  event_id: z.string(),
  occurred_at: z.string().nullable(),
  display_occurred_at: z.string().nullable(),
  display_timezone: z.string(),
  alert_ids: z.array(z.string()).default([]),
  identity_id: z.string().nullable(),
  identity_name: z.string().nullable(),
  asset_id: z.string().nullable(),
  asset_name: z.string().nullable(),
  event_source: z.string(),
  event_code: z.string(),
  action: z.string(),
  outcome: z.string(),
  severity: z.string().nullable(),
  detection_reference: z.string().nullable(),
  correlation_ids: z.array(z.string()).default([]),
  evidence_summary: z.string(),
  timestamp_reliability: z.enum(['reliable', 'clock_skew', 'missing']),
  clock_skew_seconds: z.number().nullable(),
  data_class: z.string(),
});
export type TimelineEntryView = z.infer<typeof timelineEntryViewSchema>;

export const timelineResponseSchema = z.object({
  items: z.array(timelineEntryViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
  reconstructed_sequence_not_proven_attack_chain: z.boolean().default(true),
});
export type TimelineResponse = z.infer<typeof timelineResponseSchema>;

export const behaviorAnomalyViewSchema = z.object({
  id: z.string(),
  identity_id: z.string(),
  identity_name: z.string(),
  feature: z.string(),
  method: z.string(),
  method_version: z.string(),
  analysis_start: z.string(),
  analysis_end: z.string(),
  observed: z.record(z.string(), z.unknown()),
  comparison: z.record(z.string(), z.unknown()),
  reason: z.string(),
  sufficiency: baselineSufficiencySchema,
  evidence: z.array(evidenceRefSchema).default([]),
  data_class: z.string(),
  detected_at: z.string(),
  result_type: z.literal('statistical').default('statistical'),
});
export type BehaviorAnomalyView = z.infer<typeof behaviorAnomalyViewSchema>;

export const behaviorAnomalyListResponseSchema = z.object({
  items: z.array(behaviorAnomalyViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type BehaviorAnomalyListResponse = z.infer<typeof behaviorAnomalyListResponseSchema>;

export const privilegeExposureViewSchema = z.object({
  identity_id: z.string(),
  identity_name: z.string().nullable(),
  privilege_status: z.enum(['verified', 'unknown']),
  privilege_basis: z.array(evidenceRefSchema).default([]),
  privilege_tier: z.string().nullable(),
  assessment: z.string(),
  related_asset_ids: z.array(z.string()).default([]),
  related_event_ids: z.array(z.string()).default([]),
  related_alert_ids: z.array(z.string()).default([]),
  risk_score: z.number().int().nullable(),
  risk_category: riskCategorySchema.nullable(),
  data_class: z.string(),
  method_version: z.string(),
});
export type PrivilegeExposureView = z.infer<typeof privilegeExposureViewSchema>;

export const privilegeExposureListResponseSchema = z.object({
  items: z.array(privilegeExposureViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type PrivilegeExposureListResponse = z.infer<typeof privilegeExposureListResponseSchema>;

export const analyticsOperationResultSchema = z.object({
  action: z.string(),
  scope: z.string(),
  identities_processed: z.number().int(),
  records_created: z.number().int(),
  limitations: z.array(z.string()).default([]),
});
export type AnalyticsOperationResult = z.infer<typeof analyticsOperationResultSchema>;

export const identityInvestigationViewSchema = z.object({
  identity_id: z.string(),
  identity_name: z.string(),
  risk: identityRiskProfileViewSchema,
  correlations: z.array(correlationViewSchema).default([]),
  timeline: z.array(timelineEntryViewSchema).default([]),
  anomalies: z.array(behaviorAnomalyViewSchema).default([]),
  privilege: privilegeExposureViewSchema,
  limitations: z.array(z.string()).default([]),
});
export type IdentityInvestigationView = z.infer<typeof identityInvestigationViewSchema>;

export const assetInvestigationViewSchema = z.object({
  asset_id: z.string(),
  asset_name: z.string(),
  correlations: z.array(correlationViewSchema).default([]),
  timeline: z.array(timelineEntryViewSchema).default([]),
  limitations: z.array(z.string()).default([]),
});
export type AssetInvestigationView = z.infer<typeof assetInvestigationViewSchema>;

export interface RiskOverviewQuery {
  limit?: number;
  cursor?: string | null;
  category?: string;
  status?: string;
}

export interface BehaviorAnomalyQuery {
  limit?: number;
  cursor?: string | null;
  identity_id?: string;
}

export interface PrivilegeExposureQuery {
  limit?: number;
  cursor?: string | null;
  verified_only?: boolean;
}

export interface RiskRecalculateQuery {
  identity_id?: string;
}

export interface CorrelationReplayQuery {
  start?: string;
  end?: string;
}

export interface CorrelationGraphQuery {
  identity_id?: string;
  asset_id?: string;
  basis?: GraphBasis;
  start?: string;
  end?: string;
  limit?: number;
}

export interface CorrelationListQuery {
  limit?: number;
  cursor?: string | null;
  identity_id?: string;
  asset_id?: string;
  basis?: GraphBasis;
  rule_id?: string;
  start?: string;
  end?: string;
}

export interface TimelineQuery {
  limit?: number;
  cursor?: string | null;
  identity_id?: string;
  asset_id?: string;
  start?: string;
  end?: string;
  display_timezone?: string;
  severity?: 'low' | 'medium' | 'high' | 'critical';
  search?: string;
}

export const aiSubjectTypeSchema = z.enum(['identity', 'asset']);
export type AISubjectType = z.infer<typeof aiSubjectTypeSchema>;

export const aiRunStatusSchema = z.enum(['completed', 'invalid_output', 'unavailable']);
export type AIRunStatus = z.infer<typeof aiRunStatusSchema>;

export const aiEvidenceRefSchema = z.object({
  type: z.enum(['event', 'alert', 'identity', 'asset', 'correlation', 'privilege_observation']),
  id: z.string(),
});
export type AIEvidenceRef = z.infer<typeof aiEvidenceRefSchema>;

export const aiMitreMappingSchema = z.object({
  technique_id: z.string(),
  rationale: z.string(),
});

export const aiRecommendedActionSchema = z.object({
  type: z.enum([
    'review_identity',
    'review_asset',
    'review_alert',
    'review_correlation',
    'collect_additional_telemetry',
    'escalate_to_analyst',
  ]),
  rationale: z.string(),
  evidence_refs: z.array(z.string()).default([]),
});

export const investigationOutputSchema = z.object({
  summary: z.string(),
  severity_rationale: z.string(),
  evidence: z.array(aiEvidenceRefSchema),
  mitre_mapping: z.array(aiMitreMappingSchema).default([]),
  confidence: z.number().min(0).max(1),
  confidence_basis: z.string(),
  missing_evidence: z.array(z.string()).default([]),
  investigation_steps: z.array(z.string()),
  recommended_actions: z.array(aiRecommendedActionSchema).default([]),
  limitations: z.array(z.string()),
});
export type InvestigationOutput = z.infer<typeof investigationOutputSchema>;

export const investigationRunViewSchema = z.object({
  id: z.string(),
  subject_type: aiSubjectTypeSchema,
  subject_id: z.string(),
  incident_id: z.string().nullable().default(null),
  status: aiRunStatusSchema,
  provider: z.literal('ollama'),
  model_name: z.string(),
  request_sha256: z.string(),
  response: investigationOutputSchema.nullable(),
  error: z.string().nullable(),
  created_by: z.string().nullable(),
  created_at: z.string(),
  finished_at: z.string().nullable(),
  model_generated: z.boolean(),
  limitations: z.array(z.string()).default([]),
});
export type InvestigationRunView = z.infer<typeof investigationRunViewSchema>;

export const investigationRunListResponseSchema = z.object({
  items: z.array(investigationRunViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type InvestigationRunListResponse = z.infer<typeof investigationRunListResponseSchema>;

export const modelConfigurationViewSchema = z.object({
  id: z.string(),
  provider: z.literal('ollama'),
  model_name: z.string(),
  base_url: z.string(),
  enabled: z.boolean(),
  secret_configured: z.boolean(),
  created_at: z.string(),
  updated_at: z.string(),
});
export type ModelConfigurationView = z.infer<typeof modelConfigurationViewSchema>;

export const modelConfigurationListResponseSchema = z.object({
  items: z.array(modelConfigurationViewSchema),
  limitations: z.array(z.string()).default([]),
});
export type ModelConfigurationListResponse = z.infer<typeof modelConfigurationListResponseSchema>;

export interface InvestigationCreatePayload {
  subject_type: AISubjectType;
  subject_id: string;
  incident_id?: string | null;
  focus?: string | null;
}

export interface InvestigationRunQuery {
  limit?: number;
  cursor?: string | null;
  subject_type?: AISubjectType;
  subject_id?: string;
  incident_id?: string | null;
}

export interface ModelConfigurationUpdatePayload {
  model_name?: string;
  base_url?: string;
  enabled?: boolean;
  secret_ref?: string | null;
}

export const incidentSeveritySchema = z.enum(['low', 'medium', 'high', 'critical']);
export type IncidentSeverity = z.infer<typeof incidentSeveritySchema>;

export const incidentStatusSchema = z.enum([
  'new',
  'investigating',
  'contained_simulated',
  'closed',
]);
export type IncidentStatus = z.infer<typeof incidentStatusSchema>;

export const incidentEventRelationSchema = z.enum(['trigger', 'context', 'analyst_added']);
export type IncidentEventRelation = z.infer<typeof incidentEventRelationSchema>;

export const incidentViewSchema = z.object({
  id: z.string(),
  title: z.string(),
  severity: incidentSeveritySchema,
  status: incidentStatusSchema,
  assigned_to: z.string().nullable().default(null),
  opened_by: z.string().nullable().default(null),
  closed_at: z.string().nullable().default(null),
  closure_summary: z.string().nullable().default(null),
  created_at: z.string(),
  updated_at: z.string(),
  alert_ids: z.array(z.string()).default([]),
  normalized_event_ids: z.array(z.string()).default([]),
  evidence_count: z.number().int().default(0),
});
export type IncidentView = z.infer<typeof incidentViewSchema>;

export const incidentListResponseSchema = z.object({
  items: z.array(incidentViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type IncidentListResponse = z.infer<typeof incidentListResponseSchema>;

export const incidentNoteViewSchema = z.object({
  id: z.string(),
  incident_id: z.string(),
  author_user_id: z.string().nullable().default(null),
  body: z.string(),
  created_at: z.string(),
});
export type IncidentNoteView = z.infer<typeof incidentNoteViewSchema>;

export const incidentEventViewSchema = z.object({
  id: z.string(),
  incident_id: z.string(),
  alert_id: z.string().nullable().default(null),
  normalized_event_id: z.string().nullable().default(null),
  relation: incidentEventRelationSchema,
  added_by: z.string().nullable().default(null),
  created_at: z.string(),
});
export type IncidentEventView = z.infer<typeof incidentEventViewSchema>;

export const incidentTimelineItemSchema = z.object({
  id: z.string(),
  kind: z.enum(['incident', 'event', 'note', 'evidence', 'transition', 'response']),
  at: z.string(),
  summary: z.string(),
  details: z.record(z.string(), z.unknown()).default({}),
});
export type IncidentTimelineItem = z.infer<typeof incidentTimelineItemSchema>;

export const incidentTimelineResponseSchema = z.object({
  incident_id: z.string(),
  items: z.array(incidentTimelineItemSchema),
  limitations: z.array(z.string()).default([]),
});
export type IncidentTimelineResponse = z.infer<typeof incidentTimelineResponseSchema>;

export const incidentReportViewSchema = z.object({
  incident: incidentViewSchema,
  timeline: incidentTimelineResponseSchema,
  evidence_ids: z.array(z.string()).default([]),
  limitations: z.array(z.string()).default([]),
});
export type IncidentReportView = z.infer<typeof incidentReportViewSchema>;

export const evidenceViewSchema = z.object({
  id: z.string(),
  incident_id: z.string(),
  normalized_event_id: z.string().nullable().default(null),
  sha256: z.string(),
  source_type: z.enum(['event', 'upload', 'export']),
  source_identifier: z.string(),
  collected_at: z.string(),
  collected_by: z.string().nullable().default(null),
  mime_type: z.string().nullable().default(null),
  byte_size: z.number().int(),
  original_filename: z.string().nullable().default(null),
  data_class: dataClassSchema,
});
export type EvidenceView = z.infer<typeof evidenceViewSchema>;

export const evidenceListResponseSchema = z.object({
  items: z.array(evidenceViewSchema),
  limitations: z.array(z.string()).default([]),
});
export type EvidenceListResponse = z.infer<typeof evidenceListResponseSchema>;

export const evidenceCustodyViewSchema = z.object({
  id: z.string(),
  evidence_id: z.string(),
  action: z.enum(['collected', 'transferred', 'verified', 'exported']),
  actor_user_id: z.string().nullable().default(null),
  at: z.string(),
  sha256: z.string().nullable().default(null),
  matched: z.boolean().nullable().default(null),
  detail: z.record(z.string(), z.unknown()).default({}),
});

export const evidenceCustodyResponseSchema = z.object({
  evidence_id: z.string(),
  items: z.array(evidenceCustodyViewSchema),
});
export type EvidenceCustodyResponse = z.infer<typeof evidenceCustodyResponseSchema>;

export const evidenceVerifyViewSchema = z.object({
  evidence_id: z.string(),
  expected_sha256: z.string(),
  actual_sha256: z.string(),
  matched: z.boolean(),
  verified_at: z.string(),
  limitations: z.array(z.string()).default([]),
});
export type EvidenceVerifyView = z.infer<typeof evidenceVerifyViewSchema>;

export const evidenceDownloadViewSchema = z.object({
  evidence_id: z.string(),
  filename: z.string(),
  mime_type: z.string(),
  content_base64: z.string(),
  sha256: z.string(),
  limitations: z.array(z.string()).default([]),
});
export type EvidenceDownloadView = z.infer<typeof evidenceDownloadViewSchema>;

export const playbookViewSchema = z.object({
  id: z.string(),
  key: z.string(),
  title: z.string(),
  description: z.string(),
  mode: z.enum(['simulation', 'live']),
  action_type: z.enum(['disable_account', 'lock_account', 'block_ip', 'revoke_sessions']),
  enabled: z.boolean(),
  created_at: z.string(),
  updated_at: z.string(),
});
export type PlaybookView = z.infer<typeof playbookViewSchema>;

export const playbookListResponseSchema = z.object({
  items: z.array(playbookViewSchema),
  limitations: z.array(z.string()).default([]),
});
export type PlaybookListResponse = z.infer<typeof playbookListResponseSchema>;

export const responseApprovalStatusSchema = z.enum([
  'pending',
  'approved',
  'rejected',
  'expired',
  'consumed',
]);
export type ResponseApprovalStatus = z.infer<typeof responseApprovalStatusSchema>;

export const responseApprovalViewSchema = z.object({
  id: z.string(),
  incident_id: z.string(),
  playbook_id: z.string(),
  requested_by: z.string().nullable().default(null),
  approved_by: z.string().nullable().default(null),
  target_type: z.enum(['identity', 'asset', 'ip_address', 'session']),
  target_identifier: z.string(),
  environment_name: z.string(),
  status: responseApprovalStatusSchema,
  reason: z.string(),
  decided_at: z.string().nullable().default(null),
  expires_at: z.string(),
  consumed_at: z.string().nullable().default(null),
  created_at: z.string(),
  limitations: z.array(z.string()).default([]),
});
export type ResponseApprovalView = z.infer<typeof responseApprovalViewSchema>;

export const responseRequestListResponseSchema = z.object({
  items: z.array(responseApprovalViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type ResponseRequestListResponse = z.infer<typeof responseRequestListResponseSchema>;

export const responseExecutionViewSchema = z.object({
  id: z.string(),
  approval_id: z.string(),
  incident_id: z.string(),
  playbook_id: z.string(),
  mode: z.literal('simulation'),
  status: z.enum(['queued', 'succeeded', 'failed', 'rolled_back']),
  started_at: z.string(),
  finished_at: z.string().nullable().default(null),
  result: z.record(z.string(), z.unknown()).default({}),
  rollback_detail: z.record(z.string(), z.unknown()).nullable().default(null),
  actor_user_id: z.string().nullable().default(null),
  created_at: z.string(),
  limitations: z.array(z.string()).default([]),
});
export type ResponseExecutionView = z.infer<typeof responseExecutionViewSchema>;

export interface IncidentCreatePayload {
  title: string;
  severity: IncidentSeverity;
  alert_id?: string | null;
  normalized_event_id?: string | null;
}

export interface IncidentNotePayload {
  body: string;
}

export interface IncidentEventPayload {
  relation: IncidentEventRelation;
  alert_id?: string | null;
  normalized_event_id?: string | null;
}

export interface IncidentTransitionPayload {
  status: IncidentStatus;
  summary?: string | null;
}

export interface EvidenceUploadPayload {
  content_base64: string;
  filename: string;
  mime_type: string;
  data_class: z.infer<typeof dataClassSchema>;
  note?: string | null;
}

export interface ResponseRequestPayload {
  incident_id: string;
  playbook_id: string;
  target_type: 'identity' | 'asset' | 'ip_address' | 'session';
  target_identifier: string;
  environment_name: string;
  reason: string;
}

export interface ResponseDecisionPayload {
  decision: 'approve' | 'reject';
  note?: string | null;
}

export interface IncidentQuery {
  status?: IncidentStatus;
  severity?: IncidentSeverity;
  limit?: number;
  cursor?: string | null;
}

export interface ResponseRequestQuery {
  incident_id?: string | null;
  limit?: number;
  cursor?: string | null;
}

export const intelIndicatorTypeSchema = z.enum(['ip', 'domain', 'sha256']);
export type IntelIndicatorType = z.infer<typeof intelIndicatorTypeSchema>;

export const intelResultStatusSchema = z.enum([
  'ok',
  'not_configured',
  'unavailable',
  'invalid_output',
  'not_found',
  'expired',
]);
export type IntelResultStatus = z.infer<typeof intelResultStatusSchema>;

export const intelProviderNameSchema = z.enum(['fixture', 'http']);
export type IntelProviderName = z.infer<typeof intelProviderNameSchema>;

export const intelEnrichmentStatusSchema = z.enum(['active', 'invalid_output', 'unavailable']);
export type IntelEnrichmentStatus = z.infer<typeof intelEnrichmentStatusSchema>;

export const intelStatusResponseSchema = z.object({
  provider: z.enum(['', 'fixture', 'http']),
  configured: z.boolean(),
  provider_state: z.enum(['not_configured', 'fixture', 'http']),
  cache_ttl_seconds: z.number().int(),
  max_indicators: z.number().int(),
  limitations: z.array(z.string()).default([]),
});
export type IntelStatusResponse = z.infer<typeof intelStatusResponseSchema>;

export const intelEnrichmentViewSchema = z.object({
  id: z.string(),
  indicator_id: z.string(),
  provider: intelProviderNameSchema,
  provider_ref: z.string().nullable().default(null),
  fetched_at: z.string(),
  expires_at: z.string(),
  confidence: z.number().nullable().default(null),
  attribution: z.string().nullable().default(null),
  reputation: z.string().nullable().default(null),
  status: intelEnrichmentStatusSchema,
});
export type IntelEnrichmentView = z.infer<typeof intelEnrichmentViewSchema>;

export const intelIndicatorViewSchema = z.object({
  id: z.string(),
  indicator_type: intelIndicatorTypeSchema,
  value: z.string(),
  first_seen_at: z.string(),
  data_class: z.enum(['lab_live', 'synthetic_fixture', 'demo']),
});
export type IntelIndicatorView = z.infer<typeof intelIndicatorViewSchema>;

export const intelEnrichResponseSchema = z.object({
  indicator: intelIndicatorViewSchema.nullable().default(null),
  enrichments: z.array(intelEnrichmentViewSchema).default([]),
  status: intelResultStatusSchema,
  limitations: z.array(z.string()).default([]),
});
export type IntelEnrichResponse = z.infer<typeof intelEnrichResponseSchema>;

export const intelIndicatorListResponseSchema = z.object({
  items: z.array(intelIndicatorViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type IntelIndicatorListResponse = z.infer<typeof intelIndicatorListResponseSchema>;

export const intelIndicatorDetailResponseSchema = z.object({
  indicator: intelIndicatorViewSchema,
  enrichments: z.array(intelEnrichmentViewSchema),
  limitations: z.array(z.string()).default([]),
});
export type IntelIndicatorDetailResponse = z.infer<typeof intelIndicatorDetailResponseSchema>;

export const telemetryContextViewSchema = z.object({
  source_id: z.string().nullable().default(null),
  source_name: z.string().nullable().default(null),
  source_type: z.string(),
  status: z.string(),
  gap_type: z.string(),
  affected_rules: z.array(z.string()).default([]),
  observed_at: z.string().nullable().default(null),
});
export type TelemetryContextView = z.infer<typeof telemetryContextViewSchema>;

export const feedbackReviewStatusSchema = z.enum([
  'open',
  'reviewed',
  'rule_change_proposed',
  'closed_no_change',
]);
export type FeedbackReviewStatus = z.infer<typeof feedbackReviewStatusSchema>;

export const feedbackReviewDecisionSchema = z.enum([
  'reviewed',
  'rule_change_proposed',
  'closed_no_change',
]);
export type FeedbackReviewDecision = z.infer<typeof feedbackReviewDecisionSchema>;

export const feedbackReviewViewSchema = z.object({
  id: z.string(),
  feedback_id: z.string(),
  alert_id: z.string(),
  feedback_label: z.string(),
  feedback_reason: z.string().nullable().default(null),
  rule_key: z.string(),
  rule_version: z.string().nullable().default(null),
  version_id: z.string().nullable().default(null),
  status: feedbackReviewStatusSchema,
  reason: z.string().nullable().default(null),
  reviewed_by: z.string().nullable().default(null),
  created_at: z.string(),
  updated_at: z.string(),
});
export type FeedbackReviewView = z.infer<typeof feedbackReviewViewSchema>;

export const detectionWorkbenchResponseSchema = z.object({
  coverage_categories: z.record(z.string(), z.number().int()),
  coverage_rules: z.array(coverageRuleViewSchema),
  telemetry_gaps: z.array(telemetryContextViewSchema),
  feedback_reviews: z.array(feedbackReviewViewSchema),
  limitations: z.array(z.string()).default([]),
});
export type DetectionWorkbenchResponse = z.infer<typeof detectionWorkbenchResponseSchema>;

export const feedbackReviewListResponseSchema = z.object({
  items: z.array(feedbackReviewViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type FeedbackReviewListResponse = z.infer<typeof feedbackReviewListResponseSchema>;

export const qualityCheckItemSchema = z.object({
  code: z.string(),
  passed: z.boolean(),
  detail: z.string(),
});
export type QualityCheckItem = z.infer<typeof qualityCheckItemSchema>;

export const qualityStatusSchema = z.enum([
  'passed',
  'needs_review',
  'invalid_output',
  'unavailable',
]);
export type QualityStatus = z.infer<typeof qualityStatusSchema>;

export const qualityCheckResultViewSchema = z.object({
  id: z.string(),
  run_id: z.string(),
  method_version: z.string(),
  status: qualityStatusSchema,
  checks: z.array(qualityCheckItemSchema),
  recommendations: z.array(z.string()).default([]),
  created_at: z.string(),
  limitations: z.array(z.string()).default([]),
});
export type QualityCheckResultView = z.infer<typeof qualityCheckResultViewSchema>;

export const qualityCheckListResponseSchema = z.object({
  items: z.array(qualityCheckResultViewSchema),
  next_cursor: z.string().nullable().default(null),
  limitations: z.array(z.string()).default([]),
});
export type QualityCheckListResponse = z.infer<typeof qualityCheckListResponseSchema>;

export interface IntelEnrichPayload {
  indicator_type: IntelIndicatorType;
  value: string;
}

export interface IntelIndicatorQuery {
  limit?: number;
  cursor?: string | null;
}

export interface FeedbackReviewPayload {
  decision: FeedbackReviewDecision;
  reason?: string | null;
}

export interface FeedbackReviewQuery {
  limit?: number;
  cursor?: string | null;
}

export interface QualityCheckQuery {
  limit?: number;
  cursor?: string | null;
}
