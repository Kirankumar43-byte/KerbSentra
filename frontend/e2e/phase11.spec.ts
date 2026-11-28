import {
  allPermissions,
  expect,
  installApiRoutes,
  mfaChallenge,
  test,
  tokenResponse,
} from './fixtures';

function errorEnvelope(code: string, message: string) {
  return {
    error: {
      code,
      message,
      request_id: 'fixture-request-id',
    },
  };
}

const readOnlyPermissions = allPermissions.filter(
  (permission) =>
    ![
      'users.write',
      'events.write',
      'intel.write',
      'incidents.write',
      'evidence.write',
      'response.request',
      'response.approve',
      'response.execute',
      'ai.invoke',
      'ai.configure',
    ].includes(permission),
);

test('completes a seeded MFA challenge before establishing a session', async ({ page }) => {
  await installApiRoutes(page, {
    loginResult: mfaChallenge,
    challengeResult: tokenResponse(allPermissions),
  });
  await page.goto('/login');

  await page.getByLabel('Email').fill('analyst@lab.local');
  await page.locator('#password').fill('fixture-password');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();

  await expect(page.getByRole('heading', { name: 'Multi-factor verification' })).toBeVisible();
  await page.getByLabel('Authenticator code').fill('123456');
  await page.getByRole('button', { name: 'Verify and sign in' }).click();

  await expect(page.getByRole('navigation', { name: 'Primary navigation' })).toBeVisible();
  await expect(page.getByText('Session verified')).toBeVisible();
});

test('shows a stable error for a rejected MFA code', async ({ page }) => {
  await installApiRoutes(page, {
    loginResult: mfaChallenge,
    challengeResult: errorEnvelope('auth.mfa_invalid_code', 'Invalid verification code.'),
    challengeStatus: 401,
  });
  await page.goto('/login');

  await page.getByLabel('Email').fill('analyst@lab.local');
  await page.locator('#password').fill('fixture-password');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await page.getByLabel('Authenticator code').fill('000000');
  await page.getByRole('button', { name: 'Verify and sign in' }).click();

  await expect(page.getByTestId('mfa-challenge-error')).toContainText(
    'verification code was not accepted',
  );
  await expect(page.getByRole('navigation', { name: 'Primary navigation' })).toHaveCount(0);
});

test('accepts a recovery code as the second factor', async ({ page }) => {
  await installApiRoutes(page, {
    loginResult: mfaChallenge,
    challengeResult: tokenResponse(allPermissions),
  });
  await page.goto('/login');

  await page.getByLabel('Email').fill('analyst@lab.local');
  await page.locator('#password').fill('fixture-password');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await page.getByLabel('Verification method').selectOption('recovery_code');
  await page.getByLabel('Recovery code').fill('RECOVERY-FIXTURE-1');
  await page.getByRole('button', { name: 'Verify and sign in' }).click();

  await expect(page.getByText('Session verified')).toBeVisible();
});

test('redirects unauthenticated users to sign-in', async ({ page }) => {
  await installApiRoutes(page);
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: JSON.stringify(errorEnvelope('auth.required', 'Authentication required.')),
    }),
  );

  await page.goto('/administration');
  await expect(page).toHaveURL(/\/login$/);
});

test('restores a seeded session and signs out', async ({ seedSession, page }) => {
  await seedSession();
  await page.goto('/dashboard');
  await expect(page.getByRole('navigation', { name: 'Primary navigation' })).toBeVisible();

  await page.getByRole('button', { name: 'Operator menu' }).click();
  await page.getByRole('menuitem', { name: 'Sign out' }).click();

  await expect(page).toHaveURL(/\/login$/);
});

test('filters navigation to the permissions returned by the API', async ({ seedSession, page }) => {
  await seedSession(['rules.read']);
  await page.goto('/dashboard');

  const nav = page.getByRole('navigation', { name: 'Primary navigation' });
  await expect(nav.getByRole('link', { name: 'Detection Rules' })).toBeVisible();
  await expect(nav.getByRole('link', { name: 'Coverage' })).toBeVisible();
  await expect(nav.getByRole('link', { name: 'System Health' })).toBeVisible();
  await expect(nav.getByRole('link', { name: 'Threat Intelligence' })).toHaveCount(0);
  await expect(nav.getByRole('link', { name: 'Administration' })).toHaveCount(0);
});

test('renders a stable denied state for a route without permission', async ({
  seedSession,
  page,
}) => {
  await seedSession(['rules.read']);
  await page.goto('/administration');

  const denied = page.getByTestId('access-denied');
  await expect(denied).toBeVisible();
  await expect(denied).toContainText('Access denied');
  await expect(denied).toContainText('authz.function_denied');
});

test('moves from event review to telemetry health and missing telemetry', async ({
  seedSession,
  page,
}) => {
  await seedSession();
  await page.goto('/dashboard');

  await page.getByRole('link', { name: 'Live Events' }).click();
  await expect(page).toHaveURL(/\/live-events$/);
  await expect(page.getByText('No events returned')).toBeVisible();

  await page.getByRole('link', { name: 'Telemetry Health' }).click();
  await expect(page).toHaveURL(/\/telemetry-health$/);
  await expect(page.getByText('No sources registered')).toBeVisible();
  await expect(page.getByText('No gaps reported')).toBeVisible();
});

test('moves from rules to alerts, coverage, and the detection workbench', async ({
  seedSession,
  page,
}) => {
  await seedSession();
  await page.goto('/dashboard');

  await page.getByRole('link', { name: 'Detection Rules' }).click();
  await expect(page).toHaveURL(/\/detection-rules$/);
  await page.getByRole('link', { name: 'Alerts' }).click();
  await expect(page).toHaveURL(/\/alerts$/);
  await page.getByRole('link', { name: 'Coverage' }).click();
  await expect(page).toHaveURL(/\/coverage$/);
  await page.getByRole('link', { name: 'Detection Workbench' }).click();
  await expect(page).toHaveURL(/\/detection-workbench$/);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
});

test('runs a stored AI investigation and a deterministic quality check', async ({
  seedSession,
  page,
}) => {
  await seedSession();
  await page.goto('/ai-investigations');

  await page.getByRole('button', { name: 'View' }).click();
  await expect(page.getByRole('cell', { name: 'fixture-model' }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Run quality check' }).click();
  await expect(page.getByText('passed').first()).toBeVisible();
});

test('surfaces an unavailable AI quality check without changing the model output', async ({
  seedSession,
  page,
}) => {
  await seedSession();
  await installApiRoutes(page, {
    qualityCheckResult: errorEnvelope('ai.unavailable', 'Local model unavailable.'),
    qualityCheckStatus: 503,
  });
  await page.goto('/ai-investigations');

  await page.getByRole('button', { name: 'View' }).click();
  await page.getByRole('button', { name: 'Run quality check' }).click();
  await expect(page.getByText('Local model unavailable.')).toBeVisible();
});

test('denies AI investigation access without ai.read', async ({ seedSession, page }) => {
  await seedSession(['rules.read']);
  await page.goto('/ai-investigations');

  const denied = page.getByTestId('access-denied');
  await expect(denied).toBeVisible();
  await expect(denied).toContainText('authz.function_denied');
});

test('reviews identity risk, correlations, and timeline views', async ({ seedSession, page }) => {
  await seedSession();
  await page.goto('/dashboard');

  await page.goto('/identity-risk');
  await expect(page).toHaveURL(/\/identity-risk$/);
  await page.goto('/correlation-graph');
  await expect(page).toHaveURL(/\/correlation-graph$/);
  await page.goto('/attack-timeline');
  await expect(page).toHaveURL(/\/attack-timeline$/);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
});

test('collects incident evidence and records an audited closure transition', async ({
  seedSession,
  page,
}) => {
  await seedSession();
  const transitionBodies: unknown[] = [];
  const evidenceRequests: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/transitions') && request.method() === 'POST') {
      transitionBodies.push(JSON.parse(request.postData() ?? '{}') as unknown);
    }
    if (request.url().includes('/evidence/event') && request.method() === 'POST') {
      evidenceRequests.push(request.url());
    }
  });

  await page.goto('/incidents/incident-1');
  await page.locator('#collect-evidence-event').fill('event-1');
  await page.getByRole('button', { name: 'Collect event evidence' }).click();

  await page.locator('#incident-transition-status').selectOption('closed');
  await page.locator('#incident-transition-summary').fill('Closed after fixture review.');
  await page.getByRole('button', { name: 'Apply transition' }).click();

  await expect
    .poll(() => transitionBodies)
    .toEqual([{ status: 'closed', summary: 'Closed after fixture review.' }]);
  await expect.poll(() => evidenceRequests.length).toBe(1);
});

test('labels threat intelligence attribution as untrusted', async ({ seedSession, page }) => {
  await seedSession();
  await page.goto('/threat-intel');

  await expect(page.getByText('Untrusted provider attribution')).toBeVisible();
  await page.getByRole('button', { name: 'View' }).click();
  await expect(page.getByText('Reputation (untrusted)')).toBeVisible();
});

test('shows the no-provider state when threat intelligence is unconfigured', async ({
  seedSession,
  page,
}) => {
  await seedSession();
  await installApiRoutes(page, {
    intelStatus: {
      provider: 'none',
      configured: false,
      provider_state: 'disabled',
      cache_ttl_seconds: 0,
      max_indicators: 0,
      limitations: ['No provider configured.'],
    },
  });
  await page.goto('/threat-intel');

  await expect(page.getByText('No provider configured')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Enrich indicator' })).toBeDisabled();
});

test('shows a stable error for invalid threat intelligence input', async ({
  seedSession,
  page,
}) => {
  await seedSession();
  await installApiRoutes(page, {
    intelEnrichResult: errorEnvelope('intel.invalid_indicator', 'Indicator value was rejected.'),
    intelEnrichStatus: 400,
  });
  await page.goto('/threat-intel');

  await page.getByLabel('Indicator value').fill('not a valid indicator');
  await page.getByRole('button', { name: 'Enrich indicator' }).click();
  await expect(page.getByText('Indicator value was rejected.')).toBeVisible();
});

test('labels simulation output as diagnostic rather than proof', async ({ seedSession, page }) => {
  await seedSession();
  await page.goto('/response');

  await page.getByRole('button', { name: 'Execute simulation' }).click();
  await expect(page.getByText(/Diagnostic simulation result/)).toBeVisible();
});

test('denies response simulation access without response.read', async ({ seedSession, page }) => {
  await seedSession(['rules.read']);
  await page.goto('/response');

  await expect(page.getByTestId('access-denied')).toBeVisible();
});

test('hides write controls from a viewer with read-only permissions', async ({
  seedSession,
  page,
}) => {
  await seedSession(readOnlyPermissions);
  await page.goto('/administration');

  await expect(page.getByText('No matching operators')).toHaveCount(0);
  await expect(page.getByRole('button', { name: /Reset MFA for/ })).toHaveCount(0);
});

test('records an administrator MFA reset reason', async ({ seedSession, page }) => {
  await seedSession();
  const resetBodies: unknown[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/mfa/reset') && request.method() === 'POST') {
      resetBodies.push(JSON.parse(request.postData() ?? '{}') as unknown);
    }
  });

  await page.goto('/administration');
  await page.getByRole('button', { name: 'Reset MFA for Lab Analyst' }).click();
  await page.getByLabel('Reason').fill('Lost authenticator');
  await page.getByRole('dialog').getByRole('button', { name: 'Reset MFA' }).click();

  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(resetBodies).toEqual([{ reason: 'Lost authenticator', require_mfa: false }]);
});
