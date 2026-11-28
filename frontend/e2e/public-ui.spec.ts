import { expect, test } from '@playwright/test';

test('renders the public homepage with console access and platform sections', async ({ page }) => {
  await page.goto('/');

  await expect(
    page.getByRole('heading', { name: 'Defend Identity. Detect Threats. Secure Your Enterprise.' }),
  ).toBeVisible();
  await expect(
    page.getByText(
      'KERBSENTRA is an identity threat intelligence and AI-assisted security operations platform designed to correlate security evidence, uncover identity risks and help security teams investigate threats with confidence.',
    ),
  ).toBeVisible();
  await expect(page.getByRole('link', { name: 'Open Security Console' })).toHaveAttribute(
    'href',
    '/dashboard',
  );
  await expect(page.getByRole('navigation', { name: 'Public navigation' })).toBeVisible();

  for (const section of ['platform', 'features', 'intelligence', 'architecture', 'about']) {
    await expect(page.locator(`#${section}`)).toHaveCount(1);
  }
  await expect(page.getByRole('link', { name: 'View Demo Environment' })).toHaveAttribute(
    'href',
    '/demo',
  );
  await expect(page.getByText('Demo data · fictional values')).toBeVisible();
});

test('switches between dark and light SOC themes and persists the choice', async ({ page }) => {
  await page.goto('/');

  const readTheme = () =>
    page.evaluate(() => ({
      canvas: getComputedStyle(document.documentElement).getPropertyValue('--canvas').trim(),
      meta: document.querySelector('meta[name="theme-color"]')?.getAttribute('content'),
    }));

  const toggle = page.getByRole('button', { name: 'Switch to light theme' });
  await expect(toggle).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

  const darkState = await readTheme();
  expect(darkState.canvas).toBe('#050914');
  expect(darkState.meta).toBe('#050914');

  await toggle.click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');

  const lightState = await readTheme();
  expect(lightState.canvas).toBe('#f4f7fb');
  expect(lightState.meta).toBe('#f4f7fb');
  await expect(page.locator('body')).toHaveCSS('color', 'rgb(15, 23, 42)');

  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(page.getByRole('button', { name: 'Switch to dark theme' })).toBeVisible();

  await page.getByRole('button', { name: 'Switch to dark theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  expect((await readTheme()).meta).toBe('#050914');
  await expect(page.locator('body')).toHaveCSS('color', 'rgb(241, 245, 249)');
});

test('honors reduced motion for decorative card animation', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/login');

  const duration = await page
    .locator('.card-enter')
    .first()
    .evaluate((element) => getComputedStyle(element).animationDuration);
  expect(Number.parseFloat(duration)).toBeLessThan(0.1);
});

test('renders the synthetic demo workspace with explicit demo labeling', async ({ page }) => {
  await page.goto('/demo');

  await expect(page.getByText('DEMO ENVIRONMENT', { exact: true })).toBeVisible();
  await expect(
    page.getByRole('heading', { name: /Explore KerbSentra without touching/ }),
  ).toBeVisible();
  await expect(page.getByText('northwind.lab', { exact: false }).first()).toBeVisible();
  await expect(page.getByRole('table', { name: 'Demo identity records' })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Synthetic security events' })).toBeVisible();
  await expect(page.getByText(/Synthetic data\. Not live telemetry\./i).first()).toBeVisible();
});

test('keeps public navigation usable at mobile, tablet, and desktop widths', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');

  const mobileTrigger = page.getByRole('button', { name: 'Open public navigation' });
  await expect(mobileTrigger).toBeVisible();
  await mobileTrigger.click();
  await expect(page.getByRole('navigation', { name: 'Mobile public navigation' })).toBeVisible();
  await page.keyboard.press('Escape');

  await page.setViewportSize({ width: 834, height: 1112 });
  await expect(mobileTrigger).toBeVisible();

  await page.setViewportSize({ width: 1440, height: 900 });
  await expect(page.getByRole('navigation', { name: 'Public navigation' })).toBeVisible();
  await expect(mobileTrigger).toBeHidden();
});

test('renders the sign-in page with a return link and accessible form', async ({ page }) => {
  await page.goto('/login');

  await expect(page.getByRole('heading', { name: 'Operator sign in' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Back to public site' })).toHaveAttribute(
    'href',
    '/',
  );
  await expect(page.getByRole('textbox', { name: 'Email' })).toBeVisible();
  await expect(page.getByRole('textbox', { name: 'Password', exact: true })).toBeVisible();
});

test('shows a safe sign-in error when an authentication security control is unavailable', async ({
  page,
}) => {
  await page.route('**/api/v1/auth/login', (route) =>
    route.fulfill({
      status: 503,
      contentType: 'application/json',
      headers: { 'retry-after': '900' },
      body: JSON.stringify({
        error: {
          code: 'security.control_unavailable',
          message: 'rate limiting is unavailable',
          request_id: 'req-unavailable',
        },
      }),
    }),
  );
  await page.goto('/login');

  await page.getByRole('textbox', { name: 'Email' }).fill('analyst@lab.local');
  await page.getByRole('textbox', { name: 'Password', exact: true }).fill('wrong-password');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();

  const error = page.getByTestId('login-error');
  await expect(error).toContainText(
    'Security verification is temporarily unavailable. Try again in 900 seconds.',
  );
  await expect(error).not.toContainText('rate limiting is unavailable');
});
