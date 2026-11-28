import type { AuditLogView, SessionView, UserAdminView } from '@/types/api';

export type DemoSeverity = 'critical' | 'high' | 'medium' | 'low';

interface DemoRecord {
  id: string;
  data_class: 'demo';
  observed_at: string;
}

export interface DemoIdentity extends DemoRecord {
  principal: string;
  domain: string;
  displayName: string;
  riskScore: number;
  riskLevel: DemoSeverity;
  indicators: string[];
}

export interface DemoEndpoint extends DemoRecord {
  hostname: string;
  os: string;
  ip: string;
  health: 'healthy' | 'degraded' | 'offline';
  lastCheckIn: string;
}

export interface DemoEvent extends DemoRecord {
  source: string;
  eventId: string;
  title: string;
  severity: DemoSeverity;
  identity: string;
  endpoint: string;
}

export interface DemoAlert extends DemoRecord {
  title: string;
  severity: DemoSeverity;
  rule: string;
  mitre: string[];
  status: 'new' | 'investigating' | 'closed';
}

export interface DemoDetection extends DemoRecord {
  ruleId: string;
  name: string;
  tactic: string;
  technique: string;
  matches: number;
  confidence: number;
}

export interface DemoRiskSnapshot extends DemoRecord {
  principal: string;
  score: number;
  level: DemoSeverity;
  reason: string;
}

export interface DemoInvestigation extends DemoRecord {
  title: string;
  status: 'queued' | 'completed' | 'needs-review';
  analyst: string;
  evidenceCount: number;
}

export interface DemoIncident extends DemoRecord {
  title: string;
  severity: DemoSeverity;
  status: 'open' | 'contained' | 'closed';
  owner: string;
}

export interface DemoTelemetry extends DemoRecord {
  source: string;
  state: 'connected' | 'fixture' | 'degraded';
  lagSeconds: number;
  eventsLastHour: number;
}

export interface DemoNetworkEdge {
  id: string;
  source: string;
  target: string;
  label: string;
}

export const demoIdentities: DemoIdentity[] = [
  {
    id: 'demo-id-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:18:00Z',
    principal: 'svc-backup',
    domain: 'northwind.lab',
    displayName: 'Backup Service Account',
    riskScore: 92,
    riskLevel: 'critical',
    indicators: ['Privileged group change', 'Unusual logon source'],
  },
  {
    id: 'demo-id-002',
    data_class: 'demo',
    observed_at: '2026-11-26T12:14:00Z',
    principal: 'a.morgan',
    domain: 'northwind.lab',
    displayName: 'Avery Morgan',
    riskScore: 74,
    riskLevel: 'high',
    indicators: ['Rare workstation', 'After-hours activity'],
  },
  {
    id: 'demo-id-003',
    data_class: 'demo',
    observed_at: '2026-11-26T12:02:00Z',
    principal: 'j.patel',
    domain: 'northwind.lab',
    displayName: 'Jordan Patel',
    riskScore: 41,
    riskLevel: 'medium',
    indicators: ['New device correlation'],
  },
  {
    id: 'demo-id-004',
    data_class: 'demo',
    observed_at: '2026-11-26T11:48:00Z',
    principal: 'lab-admin',
    domain: 'northwind.lab',
    displayName: 'Lab Administrator',
    riskScore: 18,
    riskLevel: 'low',
    indicators: ['Baseline activity'],
  },
];

export const demoEndpoints: DemoEndpoint[] = [
  {
    id: 'demo-asset-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:20:00Z',
    hostname: 'NWD-WKS-014',
    os: 'Windows 11 23H2',
    ip: '192.0.2.14',
    health: 'degraded',
    lastCheckIn: '2026-11-26T12:19:00Z',
  },
  {
    id: 'demo-asset-002',
    data_class: 'demo',
    observed_at: '2026-11-26T12:19:00Z',
    hostname: 'NWD-DC-01',
    os: 'Windows Server 2022',
    ip: '192.0.2.10',
    health: 'healthy',
    lastCheckIn: '2026-11-26T12:18:00Z',
  },
  {
    id: 'demo-asset-003',
    data_class: 'demo',
    observed_at: '2026-11-26T12:16:00Z',
    hostname: 'NWD-WKS-031',
    os: 'Windows 10 22H2',
    ip: '198.51.100.31',
    health: 'offline',
    lastCheckIn: '2026-11-25T18:41:00Z',
  },
];

export const demoEvents: DemoEvent[] = [
  {
    id: 'demo-event-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:22:00Z',
    source: 'Windows Security',
    eventId: '4732',
    title: 'Member added to privileged local group',
    severity: 'high',
    identity: 'svc-backup@northwind.lab',
    endpoint: 'NWD-WKS-014',
  },
  {
    id: 'demo-event-002',
    data_class: 'demo',
    observed_at: '2026-11-26T12:11:00Z',
    source: 'Sysmon',
    eventId: '1',
    title: 'Suspicious command shell child process',
    severity: 'medium',
    identity: 'a.morgan@northwind.lab',
    endpoint: 'NWD-WKS-014',
  },
  {
    id: 'demo-event-003',
    data_class: 'demo',
    observed_at: '2026-11-26T11:57:00Z',
    source: 'Wazuh Fixture',
    eventId: '4625',
    title: 'Repeated failed logon attempts',
    severity: 'medium',
    identity: 'unknown@northwind.lab',
    endpoint: 'NWD-DC-01',
  },
  {
    id: 'demo-event-004',
    data_class: 'demo',
    observed_at: '2026-11-26T11:42:00Z',
    source: 'Windows Security',
    eventId: '4672',
    title: 'Special privileges assigned to new logon',
    severity: 'high',
    identity: 'svc-backup@northwind.lab',
    endpoint: 'NWD-DC-01',
  },
  {
    id: 'demo-event-005',
    data_class: 'demo',
    observed_at: '2026-11-26T11:31:00Z',
    source: 'Sysmon',
    eventId: '11',
    title: 'File created in sensitive directory',
    severity: 'low',
    identity: 'j.patel@northwind.lab',
    endpoint: 'NWD-WKS-031',
  },
  {
    id: 'demo-event-006',
    data_class: 'demo',
    observed_at: '2026-11-26T11:18:00Z',
    source: 'Sysmon',
    eventId: '3',
    title: 'Outbound connection to rare destination',
    severity: 'critical',
    identity: 'svc-backup@northwind.lab',
    endpoint: 'NWD-WKS-014',
  },
];

export const demoAlerts: DemoAlert[] = [
  {
    id: 'demo-alert-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:23:00Z',
    title: 'Privileged group modification by service account',
    severity: 'critical',
    rule: 'KS-WIN-4732-PRIVGROUP',
    mitre: ['T1098', 'T1078'],
    status: 'investigating',
  },
  {
    id: 'demo-alert-002',
    data_class: 'demo',
    observed_at: '2026-11-26T12:12:00Z',
    title: 'Command shell spawned by office application',
    severity: 'high',
    rule: 'KS-SYSMON-001-PROC',
    mitre: ['T1059.003'],
    status: 'new',
  },
  {
    id: 'demo-alert-003',
    data_class: 'demo',
    observed_at: '2026-11-26T11:58:00Z',
    title: 'Password spray pattern from fixture telemetry',
    severity: 'medium',
    rule: 'KS-WIN-4625-SPRAY',
    mitre: ['T1110.003'],
    status: 'new',
  },
  {
    id: 'demo-alert-004',
    data_class: 'demo',
    observed_at: '2026-11-26T11:18:00Z',
    title: 'Rare outbound destination from privileged account',
    severity: 'critical',
    rule: 'KS-SYSMON-003-OUTBOUND',
    mitre: ['T1071', 'T1098'],
    status: 'investigating',
  },
];

export const demoDetections: DemoDetection[] = [
  {
    id: 'demo-detection-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:00:00Z',
    ruleId: 'KS-WIN-4732-PRIVGROUP',
    name: 'Privileged group modification',
    tactic: 'Persistence',
    technique: 'T1098',
    matches: 14,
    confidence: 94,
  },
  {
    id: 'demo-detection-002',
    data_class: 'demo',
    observed_at: '2026-11-26T11:40:00Z',
    ruleId: 'KS-SYSMON-001-PROC',
    name: 'Suspicious child process',
    tactic: 'Execution',
    technique: 'T1059.003',
    matches: 27,
    confidence: 81,
  },
];

export const demoRiskSnapshots: DemoRiskSnapshot[] = [
  {
    id: 'demo-risk-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:18:00Z',
    principal: 'svc-backup@northwind.lab',
    score: 92,
    level: 'critical',
    reason: 'Privileged change combined with rare source host',
  },
  {
    id: 'demo-risk-002',
    data_class: 'demo',
    observed_at: '2026-11-26T12:02:00Z',
    principal: 'a.morgan@northwind.lab',
    score: 74,
    level: 'high',
    reason: 'Rare workstation and after-hours activity',
  },
];

export const demoInvestigations: DemoInvestigation[] = [
  {
    id: 'demo-inv-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:24:00Z',
    title: 'Service account privilege escalation path',
    status: 'needs-review',
    analyst: 'R. Okafor',
    evidenceCount: 9,
  },
  {
    id: 'demo-inv-002',
    data_class: 'demo',
    observed_at: '2026-11-26T12:05:00Z',
    title: 'Workstation command execution review',
    status: 'completed',
    analyst: 'M. Chen',
    evidenceCount: 5,
  },
];

export const demoIncidents: DemoIncident[] = [
  {
    id: 'demo-incident-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:25:00Z',
    title: 'Suspicious privileged activity',
    severity: 'high',
    status: 'open',
    owner: 'SOC Lab',
  },
];

export const demoTelemetry: DemoTelemetry[] = [
  {
    id: 'demo-telemetry-001',
    data_class: 'demo',
    observed_at: '2026-11-26T12:26:00Z',
    source: 'Windows Security',
    state: 'fixture',
    lagSeconds: 42,
    eventsLastHour: 318,
  },
  {
    id: 'demo-telemetry-002',
    data_class: 'demo',
    observed_at: '2026-11-26T12:26:00Z',
    source: 'Sysmon',
    state: 'connected',
    lagSeconds: 18,
    eventsLastHour: 906,
  },
  {
    id: 'demo-telemetry-003',
    data_class: 'demo',
    observed_at: '2026-11-26T12:26:00Z',
    source: 'Threat intelligence',
    state: 'degraded',
    lagSeconds: 0,
    eventsLastHour: 0,
  },
];

export const demoNetworkEdges: DemoNetworkEdge[] = [
  {
    id: 'demo-edge-001',
    source: 'demo-id-001',
    target: 'demo-asset-001',
    label: 'Privileged logon on degraded workstation',
  },
  {
    id: 'demo-edge-002',
    source: 'demo-id-001',
    target: 'demo-alert-001',
    label: 'Alert linked to service account',
  },
  {
    id: 'demo-edge-003',
    source: 'demo-id-002',
    target: 'demo-asset-002',
    label: 'Rare workstation correlation',
  },
  {
    id: 'demo-edge-004',
    source: 'demo-asset-001',
    target: 'demo-alert-004',
    label: 'Rare outbound connection from endpoint',
  },
  {
    id: 'demo-edge-005',
    source: 'demo-id-003',
    target: 'demo-asset-003',
    label: 'Baseline endpoint association',
  },
];

export const demoUsers: UserAdminView[] = [
  {
    id: 'demo-user-001',
    email: 'a.morgan@northwind.lab',
    display_name: 'Avery Morgan',
    mfa_enabled: true,
    mfa_required: true,
    disabled_at: null,
    created_at: '2026-11-20T09:00:00Z',
    updated_at: '2026-11-26T12:00:00Z',
    roles: ['Analyst'],
  },
  {
    id: 'demo-user-002',
    email: 'r.okafor@northwind.lab',
    display_name: 'Rita Okafor',
    mfa_enabled: true,
    mfa_required: true,
    disabled_at: null,
    created_at: '2026-11-18T09:00:00Z',
    updated_at: '2026-11-25T16:00:00Z',
    roles: ['Investigator'],
  },
  {
    id: 'demo-user-003',
    email: 'svc-backup@northwind.lab',
    display_name: 'Backup Service',
    mfa_enabled: false,
    mfa_required: false,
    disabled_at: null,
    created_at: '2026-11-01T09:00:00Z',
    updated_at: '2026-11-24T11:00:00Z',
    roles: ['Service'],
  },
  {
    id: 'demo-user-004',
    email: 'm.chen@northwind.lab',
    display_name: 'Ming Chen',
    mfa_enabled: true,
    mfa_required: true,
    disabled_at: '2026-11-22T10:00:00Z',
    created_at: '2026-11-17T09:00:00Z',
    updated_at: '2026-11-22T10:00:00Z',
    roles: ['Analyst'],
  },
];

export const demoSessions: SessionView[] = [
  {
    id: 'demo-session-001',
    user_id: 'demo-user-001',
    family_id: 'demo-family-001',
    ip_address: '192.0.2.44',
    user_agent: 'KerbSentra Console / Demo',
    created_at: '2026-11-26T11:50:00Z',
    expires_at: '2026-11-27T11:50:00Z',
    revoked_at: null,
    reuse_detected_at: null,
    last_used_at: '2026-11-26T12:20:00Z',
  },
  {
    id: 'demo-session-002',
    user_id: 'demo-user-002',
    family_id: 'demo-family-002',
    ip_address: '198.51.100.22',
    user_agent: 'KerbSentra Console / Demo',
    created_at: '2026-11-26T10:15:00Z',
    expires_at: '2026-11-27T10:15:00Z',
    revoked_at: null,
    reuse_detected_at: null,
    last_used_at: '2026-11-26T12:10:00Z',
  },
  {
    id: 'demo-session-003',
    user_id: 'demo-user-003',
    family_id: 'demo-family-003',
    ip_address: '203.0.113.9',
    user_agent: 'Collector / Demo',
    created_at: '2026-11-25T21:00:00Z',
    expires_at: '2026-11-26T21:00:00Z',
    revoked_at: '2026-11-26T08:00:00Z',
    reuse_detected_at: null,
    last_used_at: '2026-11-26T07:55:00Z',
  },
];

export const demoAuditEvents: AuditLogView[] = [
  {
    id: 'demo-audit-001',
    actor_user_id: 'demo-user-001',
    actor_type: 'user',
    action: 'alert.status_changed',
    target_type: 'alert',
    target_id: 'demo-alert-001',
    source_ip: '192.0.2.44',
    request_id: 'demo-req-001',
    context: { data_class: 'demo', severity: 'critical' },
    created_at: '2026-11-26T12:23:00Z',
  },
  {
    id: 'demo-audit-002',
    actor_user_id: 'demo-user-002',
    actor_type: 'user',
    action: 'investigation.created',
    target_type: 'investigation',
    target_id: 'demo-inv-001',
    source_ip: '198.51.100.22',
    request_id: 'demo-req-002',
    context: { data_class: 'demo' },
    created_at: '2026-11-26T12:24:00Z',
  },
  {
    id: 'demo-audit-003',
    actor_user_id: null,
    actor_type: 'system',
    action: 'detection.rule_matched',
    target_type: 'alert',
    target_id: 'demo-alert-002',
    source_ip: null,
    request_id: 'demo-req-003',
    context: { data_class: 'demo', rule: 'KS-SYSMON-001-PROC' },
    created_at: '2026-11-26T12:12:00Z',
  },
  {
    id: 'demo-audit-004',
    actor_user_id: 'demo-user-001',
    actor_type: 'user',
    action: 'session.created',
    target_type: 'session',
    target_id: 'demo-session-001',
    source_ip: '192.0.2.44',
    request_id: 'demo-req-004',
    context: { data_class: 'demo' },
    created_at: '2026-11-26T11:50:00Z',
  },
  {
    id: 'demo-audit-005',
    actor_user_id: null,
    actor_type: 'system',
    action: 'integration.fixture_ingested',
    target_type: 'fixture',
    target_id: 'wazuh-alerts',
    source_ip: null,
    request_id: 'demo-req-005',
    context: { data_class: 'demo' },
    created_at: '2026-11-25T18:40:00Z',
  },
  {
    id: 'demo-audit-006',
    actor_user_id: 'demo-user-002',
    actor_type: 'user',
    action: 'incident.created',
    target_type: 'incident',
    target_id: 'demo-incident-001',
    source_ip: '198.51.100.22',
    request_id: 'demo-req-006',
    context: { data_class: 'demo' },
    created_at: '2026-11-25T15:30:00Z',
  },
];

interface DemoStatistic {
  label: string;
  value: number;
  suffix?: string;
  tone: 'cyan' | 'blue' | 'amber' | 'green' | 'red' | 'violet';
}

export const demoStatistics: DemoStatistic[] = [
  { label: 'Security Events Monitored', value: 18420, tone: 'cyan' },
  { label: 'Detection Rules', value: 31, tone: 'blue' },
  { label: 'Investigations', value: 128, tone: 'violet' },
  { label: 'Identity Assets', value: 486, tone: 'blue' },
  { label: 'Risky Accounts', value: 12, tone: 'amber' },
  { label: 'Threat Coverage', value: 78, suffix: '%', tone: 'green' },
];

export const demoOverviewMetrics = {
  securityAlerts: 24,
  criticalAlerts: 6,
  identityRiskIndicators: 18,
  suspiciousAuthEvents: 42,
  failedLoginPatterns: 9,
  detectionActivity: 31,
  activeInvestigations: 5,
  endpointStatusHealthy: 12,
  integrationHealth: 86,
  recentSecurityEvents: 18420,
  incidentResponseOpen: 3,
};

export const demoTrend = [
  { day: '2026-11-20', count: 18 },
  { day: '2026-11-21', count: 26 },
  { day: '2026-11-22', count: 21 },
  { day: '2026-11-23', count: 34 },
  { day: '2026-11-24', count: 29 },
  { day: '2026-11-25', count: 41 },
  { day: '2026-11-26', count: 37 },
];

export const demoSeverityDistribution = [
  { severity: 'critical' as DemoSeverity, count: 6, percentage: 25 },
  { severity: 'high' as DemoSeverity, count: 8, percentage: 33 },
  { severity: 'medium' as DemoSeverity, count: 7, percentage: 29 },
  { severity: 'low' as DemoSeverity, count: 3, percentage: 13 },
];

export const demoIntegrations = [
  {
    id: 'demo-int-1',
    kind: 'windows_security',
    mode: 'fixture',
    status: 'healthy',
    last_sync: '2026-11-26T12:20:00Z',
    detail: 'Synthetic fixture feed',
  },
  {
    id: 'demo-int-2',
    kind: 'sysmon',
    mode: 'fixture',
    status: 'healthy',
    last_sync: '2026-11-26T12:18:00Z',
    detail: 'Synthetic fixture feed',
  },
  {
    id: 'demo-int-3',
    kind: 'directory',
    mode: 'fixture',
    status: 'degraded',
    last_sync: '2026-11-26T11:42:00Z',
    detail: 'Demo sync delay',
  },
  {
    id: 'demo-int-4',
    kind: 'threat_intel',
    mode: 'disabled',
    status: 'not_configured',
    last_sync: null,
    detail: 'Configuration required',
  },
];

export const demoRules = [
  {
    id: 'demo-rule-1',
    key: 'KS-WIN-4732-PRIVGROUP',
    title: 'Privileged group modification',
    severity: 'high',
    status: 'active',
    source_type: 'native',
    updated_at: '2026-11-26T10:00:00Z',
  },
  {
    id: 'demo-rule-2',
    key: 'KS-SYSMON-001-PROC',
    title: 'Suspicious child process',
    severity: 'medium',
    status: 'active',
    source_type: 'native',
    updated_at: '2026-11-26T09:30:00Z',
  },
  {
    id: 'demo-rule-3',
    key: 'KS-WIN-4625-SPRAY',
    title: 'Password spray pattern',
    severity: 'medium',
    status: 'active',
    source_type: 'native',
    updated_at: '2026-11-25T16:20:00Z',
  },
];

export const demoCoverage = {
  total_rules: 31,
  active_rules: 28,
  categories: [
    { category: 'Credential Access', rules: 8, coverage: 82 },
    { category: 'Privilege Escalation', rules: 6, coverage: 76 },
    { category: 'Persistence', rules: 5, coverage: 71 },
    { category: 'Lateral Movement', rules: 4, coverage: 64 },
  ],
};

export const demoThreatIntelIndicators = [
  {
    id: 'demo-ti-1',
    indicator_type: 'ipv4',
    indicator_value: '198.51.100.77',
    confidence: 'high',
    source: 'Demo feed',
    last_seen_at: '2026-11-26T12:05:00Z',
    data_class: 'demo',
  },
  {
    id: 'demo-ti-2',
    indicator_type: 'domain',
    indicator_value: 'example-login.test',
    confidence: 'medium',
    source: 'Demo feed',
    last_seen_at: '2026-11-26T11:20:00Z',
    data_class: 'demo',
  },
];

export const demoResponseRequests = [
  {
    id: 'demo-rr-1',
    incident_id: 'demo-incident-001',
    target_type: 'identity',
    target_identifier: 'svc-backup@northwind.lab',
    status: 'pending',
    expires_at: '2026-11-26T14:00:00Z',
  },
  {
    id: 'demo-rr-2',
    incident_id: 'demo-incident-001',
    target_type: 'asset',
    target_identifier: 'NWD-WKS-014',
    status: 'approved',
    expires_at: '2026-11-26T13:30:00Z',
  },
];

export const demoDirectorySync = {
  status: 'healthy',
  lastSync: '2026-11-26T12:10:00Z',
  nextSync: '2026-11-26T12:40:00Z',
  source: 'northwind.lab (synthetic AD fixture)',
  usersSynced: 486,
  groupsSynced: 64,
  errors: 1,
  history: [
    {
      id: 'ds-1',
      at: '2026-11-26T12:10:00Z',
      status: 'success',
      users: 486,
      groups: 64,
      detail: 'Delta sync completed',
    },
    {
      id: 'ds-2',
      at: '2026-11-26T11:40:00Z',
      status: 'success',
      users: 486,
      groups: 64,
      detail: 'Delta sync completed',
    },
    {
      id: 'ds-3',
      at: '2026-11-26T11:10:00Z',
      status: 'warning',
      users: 485,
      groups: 64,
      detail: '1 object skipped due to schema mismatch',
    },
  ],
};

export const demoWindowsEndpoints = [
  {
    id: 'we-1',
    hostname: 'NWD-WKS-014',
    os: 'Windows 11 23H2',
    ip: '192.0.2.14',
    risk: 'high',
    owner: 'Avery Morgan',
    status: 'degraded',
    telemetry: 'partial',
    lastSeen: '2026-11-26T12:19:00Z',
  },
  {
    id: 'we-2',
    hostname: 'NWD-DC-01',
    os: 'Windows Server 2022',
    ip: '192.0.2.10',
    risk: 'critical',
    owner: 'Directory Services',
    status: 'healthy',
    telemetry: 'healthy',
    lastSeen: '2026-11-26T12:18:00Z',
  },
  {
    id: 'we-3',
    hostname: 'NWD-WKS-031',
    os: 'Windows 10 22H2',
    ip: '198.51.100.31',
    risk: 'medium',
    owner: 'Jordan Patel',
    status: 'offline',
    telemetry: 'offline',
    lastSeen: '2026-11-25T18:41:00Z',
  },
];

export const demoLabAuthorizations = [
  {
    id: 'lab-1',
    lab_name: 'Northwind Identity Lab',
    status: 'active',
    scope: 'Synthetic AD, Windows endpoints, telemetry fixtures',
    owner: 'SOC Lab Admin',
    expires: '2026-12-31T00:00:00Z',
    simulation: 'Allowed (simulation only)',
  },
];

export const demoIdentityRiskProfiles = demoIdentities.map((i) => ({
  identityId: i.id,
  identity: i.principal,
  score: i.riskScore,
  level: i.riskLevel,
  mfa: i.principal !== 'svc-backup',
  privileged: i.principal === 'svc-backup' || i.principal === 'lab-admin',
  suspiciousLogins: i.riskScore > 70 ? 3 : 0,
  lastSeen: i.observed_at,
}));

export const demoTimeline = [
  {
    id: 'tl-1',
    at: '2026-11-26T12:22:00Z',
    title: 'Privileged group modification',
    severity: 'high',
    source: 'Windows Security',
    actor: 'svc-backup@northwind.lab',
  },
  {
    id: 'tl-2',
    at: '2026-11-26T12:11:00Z',
    title: 'Suspicious command shell child process',
    severity: 'medium',
    source: 'Sysmon',
    actor: 'a.morgan@northwind.lab',
  },
  {
    id: 'tl-3',
    at: '2026-11-26T11:57:00Z',
    title: 'Repeated failed logon attempts',
    severity: 'medium',
    source: 'Wazuh Fixture',
    actor: 'unknown@northwind.lab',
  },
  {
    id: 'tl-4',
    at: '2026-11-26T11:18:00Z',
    title: 'Rare outbound destination',
    severity: 'critical',
    source: 'Sysmon',
    actor: 'svc-backup@northwind.lab',
  },
];
export const demoPlaybooks = [
  {
    id: 'demo-pb-1',
    key: 'disable-account-sim',
    title: 'Disable account (simulation)',
    mode: 'simulation',
    enabled: true,
  },
  {
    id: 'demo-pb-2',
    key: 'isolate-host-sim',
    title: 'Isolate host (simulation)',
    mode: 'simulation',
    enabled: true,
  },
  {
    id: 'demo-pb-3',
    key: 'block-ip-sim',
    title: 'Block IP (simulation)',
    mode: 'simulation',
    enabled: true,
  },
];
