import { expect, test as base, type Page, type Route } from '@playwright/test';

export const allPermissions = [
  'users.read',
  'users.write',
  'events.read',
  'events.write',
  'telemetry.read',
  'integrations.read',
  'identities.read',
  'assets.read',
  'rules.read',
  'alerts.read',
  'incidents.read',
  'incidents.write',
  'evidence.read',
  'evidence.write',
  'response.read',
  'response.request',
  'response.approve',
  'response.execute',
  'intel.read',
  'intel.write',
  'graph.read',
  'ai.read',
  'ai.invoke',
  'ai.configure',
];

export function seededUser(permissions: string[] = allPermissions) {
  return {
    id: 'user-1',
    email: 'analyst@lab.local',
    display_name: 'Lab Analyst',
    mfa_enabled: true,
    mfa_required: false,
    disabled_at: null,
    created_at: '2026-11-26T09:00:00Z',
    updated_at: '2026-11-26T09:00:00Z',
    roles: ['analyst'],
    permissions,
  };
}

export function tokenResponse(permissions: string[] = allPermissions) {
  return {
    access_token: 'fixture-access-token',
    token_type: 'bearer' as const,
    expires_in: 3600,
    csrf_token: 'fixture-csrf-token',
    user: seededUser(permissions),
  };
}

export const mfaChallenge = {
  mfa_required: true as const,
  challenge_token: 'fixture-challenge-token',
  expires_at: '2026-11-26T12:00:00Z',
  allowed_methods: ['totp', 'recovery_code'],
};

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

const playbook = {
  id: 'playbook-1',
  key: 'SIM-LOCK-ACCOUNT',
  title: 'Simulate account lock',
  description: 'Simulates an account lock without changing directory state.',
  mode: 'simulation',
  action_type: 'lock_account',
  enabled: true,
  created_at: '2026-11-26T09:00:00Z',
  updated_at: '2026-11-26T09:00:00Z',
};

const approvedRequest = {
  id: 'approval-2',
  incident_id: 'incident-1',
  playbook_id: 'playbook-1',
  requested_by: null,
  approved_by: 'user-1',
  target_type: 'identity',
  target_identifier: 'svc_backup',
  environment_name: 'local-simulation',
  status: 'approved',
  reason: 'Simulate containment.',
  decided_at: '2026-11-26T10:11:00Z',
  expires_at: '2026-11-26T10:20:00Z',
  consumed_at: null,
  created_at: '2026-11-26T10:10:00Z',
  limitations: [],
};

const execution = {
  id: 'execution-1',
  approval_id: approvedRequest.id,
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

const investigationRun = {
  id: 'run-1',
  subject_type: 'identity',
  subject_id: 'identity-1',
  status: 'completed',
  provider: 'ollama',
  model_name: 'fixture-model',
  request_sha256: 'fixture-request-hash',
  response: null,
  error: null,
  created_by: null,
  created_at: '2026-11-26T09:00:00Z',
  finished_at: null,
  model_generated: false,
};

const qualityCheck = {
  id: 'quality-1',
  run_id: investigationRun.id,
  method_version: 'v1',
  status: 'passed',
  checks: [{ code: 'evidence_references', passed: true, detail: 'Validated references.' }],
  recommendations: [],
  created_at: '2026-11-26T10:00:00Z',
  limitations: [],
};

const modelConfiguration = {
  id: 'model-config-1',
  provider: 'ollama',
  model_name: 'fixture-model',
  base_url: 'http://127.0.0.1:11434',
  enabled: true,
  secret_configured: false,
  created_at: '2026-11-26T09:00:00Z',
  updated_at: '2026-11-26T09:00:00Z',
};

const evidenceView = {
  id: 'evidence-1',
  incident_id: 'incident-1',
  sha256: 'fixture-evidence-hash',
  source_type: 'event',
  source_identifier: 'event-1',
  collected_at: '2026-11-26T10:00:00Z',
  byte_size: 0,
  data_class: 'demo',
};

interface ApiRouteOptions {
  permissions?: string[];
  loginResult?: unknown;
  loginStatus?: number;
  challengeResult?: unknown;
  challengeStatus?: number;
  intelStatus?: unknown;
  intelEnrichResult?: unknown;
  intelEnrichStatus?: number;
  qualityCheckResult?: unknown;
  qualityCheckStatus?: number;
}

function json(route: Route, body: unknown, status = 200) {
  return route.fulfill({
    status,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });
}

export async function installApiRoutes(page: Page, options: ApiRouteOptions = {}) {
  const permissions = options.permissions ?? allPermissions;
  const user = seededUser(permissions);
  const tokens = tokenResponse(permissions);

  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();

    if (path === '/api/v1/auth/login' && method === 'POST') {
      return json(route, options.loginResult ?? tokens, options.loginStatus ?? 200);
    }
    if (path === '/api/v1/auth/mfa/challenge' && method === 'POST') {
      return json(route, options.challengeResult ?? tokens, options.challengeStatus ?? 200);
    }
    if (path === '/api/v1/auth/logout' && method === 'POST') {
      return json(route, { status: 'ok', message: 'Signed out.' });
    }
    if (path === '/api/v1/auth/refresh' && method === 'POST') {
      return json(route, tokens);
    }
    if (path === '/api/v1/auth/me' && method === 'GET') {
      return json(route, user);
    }
    if (path === '/api/v1/auth/mfa/status' && method === 'GET') {
      return json(route, {
        enabled: user.mfa_enabled,
        required: false,
        pending: false,
        recovery_codes_remaining: 4,
      });
    }
    if (path === '/api/v1/admin/users' && method === 'GET') {
      return json(route, [user]);
    }
    if (path === '/api/v1/admin/sessions' && method === 'GET') {
      return json(route, []);
    }
    if (path === '/api/v1/admin/audit' && method === 'GET') {
      return json(route, []);
    }
    if (path.match(/^\/api\/v1\/admin\/users\/[^/]+\/mfa\/reset$/) && method === 'POST') {
      return json(route, {
        user_id: 'user-1',
        enabled: false,
        required: false,
        pending: false,
        recovery_codes_remaining: 0,
        revoked_sessions: 1,
      });
    }
    if (path === '/api/v1/intel/status' && method === 'GET') {
      return json(
        route,
        options.intelStatus ?? {
          provider: 'fixture',
          configured: true,
          provider_state: 'fixture',
          cache_ttl_seconds: 300,
          max_indicators: 50,
          limitations: ['Fixture provider uses synthetic data.'],
        },
      );
    }
    if (path === '/api/v1/intel/indicators' && method === 'GET') {
      return json(route, { items: [indicator], next_cursor: null, limitations: [] });
    }
    if (path.match(/^\/api\/v1\/intel\/indicators\/[^/]+$/) && method === 'GET') {
      return json(route, { indicator, enrichments: [enrichment], limitations: [] });
    }
    if (path === '/api/v1/intel/enrich' && method === 'POST') {
      return json(
        route,
        options.intelEnrichResult ?? {
          indicator,
          enrichments: [enrichment],
          status: 'ok',
          limitations: ['Fixture provider uses synthetic data.'],
        },
        options.intelEnrichStatus ?? 200,
      );
    }
    if (path === '/api/v1/playbooks' && method === 'GET') {
      return json(route, { items: [playbook], limitations: [] });
    }
    if (path === '/api/v1/response/requests' && method === 'GET') {
      return json(route, { items: [approvedRequest], next_cursor: null, limitations: [] });
    }
    if (path.match(/^\/api\/v1\/response\/requests\/[^/]+\/execute$/) && method === 'POST') {
      return json(route, execution);
    }
    if (path.match(/^\/api\/v1\/response\/requests\/[^/]+\/decision$/) && method === 'POST') {
      return json(route, { ...approvedRequest, status: 'approved' });
    }
    if (path === '/api/v1/health' && method === 'GET') {
      return json(route, { status: 'ok', version: 'fixture' });
    }
    if (path === '/api/v1/ready' && method === 'GET') {
      return json(route, { status: 'ready', checks: [] });
    }
    if (path === '/api/v1/events' && method === 'GET') {
      return json(route, { items: [], next_cursor: null });
    }
    if (path === '/api/v1/telemetry/health' && method === 'GET') {
      return json(route, {
        sources: [],
        search: { status: 'disabled', detail: '' },
        limitations: [],
      });
    }
    if (path === '/api/v1/telemetry/gaps' && method === 'GET') {
      return json(route, { gaps: [], limitations: [] });
    }
    if (path === '/api/v1/rules' && method === 'GET') {
      return json(route, { items: [] });
    }
    if (path === '/api/v1/alerts' && method === 'GET') {
      return json(route, { items: [], next_cursor: null });
    }
    if (path === '/api/v1/coverage' && method === 'GET') {
      return json(route, {
        rules: 0,
        active_rules: 0,
        enabled_versions: 0,
        rule_tests: 0,
        mapped_rules: 0,
        unmapped_rules: 0,
        by_severity: {},
        techniques: [],
        limitations: [],
      });
    }
    if (path === '/api/v1/detection-workbench' && method === 'GET') {
      return json(route, {
        coverage_categories: {},
        coverage_rules: [],
        telemetry_gaps: [],
        feedback_reviews: [],
        limitations: [],
      });
    }
    if (path === '/api/v1/integrations/status' && method === 'GET') {
      return json(route, { items: [], limitations: [] });
    }
    if (path === '/api/v1/lab/status' && method === 'GET') {
      return json(route, {
        current_authorization: null,
        lab_live_ingestion_allowed: false,
        limitations: [],
      });
    }
    if (path === '/api/v1/identities' && method === 'GET') {
      return json(route, { items: [], next_cursor: null });
    }
    if (path === '/api/v1/assets' && method === 'GET') {
      return json(route, { items: [], next_cursor: null });
    }
    if (path.match(/^\/api\/v1\/identities\/[^/]+\/risk$/) && method === 'GET') {
      return json(route, {
        identity_id: 'id-1',
        identity_source: 'active_directory',
        display_name: 'Lab Identity',
        account_name: 'lab',
        privileged_status: 'unknown',
        related_alert_count: 0,
        related_event_count: 0,
        current_score: 0,
        current_category: 'Low',
        risk_status: 'observed',
        sufficiency: 'insufficient',
        calculation_version: 'v1',
        config_hash: 'fixture',
        last_calculated_at: null,
        last_activity_at: null,
        data_class: 'demo',
        data_source: 'directory',
      });
    }
    if (path === '/api/v1/analytics/identity-risk' && method === 'GET') {
      return json(route, { items: [] });
    }
    if (path === '/api/v1/analytics/identity-anomalies' && method === 'GET') {
      return json(route, { items: [] });
    }
    if (path === '/api/v1/analytics/privilege-exposure' && method === 'GET') {
      return json(route, { items: [] });
    }
    if (path === '/api/v1/correlations/graph' && method === 'GET') {
      return json(route, { nodes: [], edges: [] });
    }
    if (
      (path === '/api/v1/correlations' ||
        path.match(/^\/api\/v1\/identities\/[^/]+\/correlations$/)) &&
      method === 'GET'
    ) {
      return json(route, { items: [] });
    }
    if (
      (path === '/api/v1/timeline' || path.match(/^\/api\/v1\/identities\/[^/]+\/timeline$/)) &&
      method === 'GET'
    ) {
      return json(route, { items: [] });
    }
    if (path === '/api/v1/investigations' && method === 'GET') {
      return json(route, {
        items: [investigationRun],
        next_cursor: null,
        limitations: [],
      });
    }
    if (path.match(/^\/api\/v1\/incidents\/[^/]+\/investigations$/) && method === 'GET') {
      return json(route, { items: [investigationRun] });
    }
    if (path === '/api/v1/model-configurations' && method === 'GET') {
      return json(route, { items: [modelConfiguration], limitations: [] });
    }
    if (path.match(/^\/api\/v1\/investigations\/[^/]+\/quality-checks$/) && method === 'POST') {
      return json(
        route,
        options.qualityCheckResult ?? qualityCheck,
        options.qualityCheckStatus ?? 200,
      );
    }
    if (path.match(/^\/api\/v1\/investigations\/[^/]+\/quality-checks$/) && method === 'GET') {
      return json(route, { items: [qualityCheck], next_cursor: null, limitations: [] });
    }
    if (path.match(/^\/api\/v1\/investigations\/[^/]+$/) && method === 'GET') {
      return json(route, investigationRun);
    }
    if (path === '/api/v1/incidents' && method === 'GET') {
      return json(route, { items: [] });
    }
    if (path.match(/^\/api\/v1\/incidents\/[^/]+\/evidence$/) && method === 'GET') {
      return json(route, { items: [] });
    }
    if (path.match(/^\/api\/v1\/incidents\/[^/]+\/evidence\/event$/) && method === 'POST') {
      return json(route, evidenceView);
    }
    if (path.match(/^\/api\/v1\/incidents\/[^/]+\/transitions$/) && method === 'POST') {
      return json(route, {
        id: 'incident-1',
        title: 'Fixture incident',
        severity: 'high',
        status: 'closed',
        closure_summary: 'Closed in fixture.',
        created_at: '2026-11-26T09:00:00Z',
        updated_at: '2026-11-26T10:00:00Z',
      });
    }
    if (path.match(/^\/api\/v1\/incidents\/[^/]+$/) && method === 'GET') {
      return json(route, {
        id: 'incident-1',
        title: 'Fixture incident',
        severity: 'high',
        status: 'new',
        created_at: '2026-11-26T09:00:00Z',
        updated_at: '2026-11-26T10:00:00Z',
      });
    }

    return json(
      route,
      {
        error: {
          code: 'http_404',
          message: 'fixture route not found',
          request_id: 'fixture-404',
        },
      },
      404,
    );
  });
}

export async function seedSessionCookie(page: Page) {
  await page.addInitScript(() => {
    document.cookie = 'kerbsentra_csrf=fixture-csrf-token; Path=/; SameSite=Strict';
  });
}

export interface SeededSessionFixtures {
  seedSession: (permissions?: string[]) => Promise<void>;
}

export const test = base.extend<SeededSessionFixtures>({
  seedSession: async ({ page }, provide) => {
    await provide(async (permissions?: string[]) => {
      await seedSessionCookie(page);
      await installApiRoutes(page, { permissions });
    });
  },
});

export { expect };
