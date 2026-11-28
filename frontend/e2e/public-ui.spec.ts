import { expect, test } from '@playwright/test';

test('renders the public homepage with console access and platform sections', async ({ page }) => {
  await page.goto('/');

  await expect(
    page.getByRole('heading', { name: 'Defend Identity. Detect Threats. Secure Your Enterprise.' }),
  ).toBeVisible();
  await expect(
    page.getByText(
      'KerbSentra is an AI-assisted security operations and identity threat intelligence platform designed to monitor, investigate, and understand enterprise security threats.',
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
  await expect(page.getByText('Demo data · fictional values')).toBeVisible();
});

test('switches between dark and light SOC themes and persists the choice', async ({ page }) => {
  await page.goto('/');

  const toggle = page.getByRole('button', { name: 'Switch to light theme' });
  await expect(toggle).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

  await toggle.click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');

  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(page.getByRole('button', { name: 'Switch to dark theme' })).toBeVisible();

  await page.getByRole('button', { name: 'Switch to dark theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('renders the synthetic demo workspace with explicit demo labeling', async ({ page }) => {
  await page.goto('/demo');

  await expect(page.getByText('DEMO ENVIRONMENT')).toBeVisible();
  await expect(
    page.getByRole('heading', { name: /Explore KerbSentra without touching/ }),
  ).toBeVisible();
  await expect(page.getByText('northwind.lab', { exact: false }).first()).toBeVisible();
  await expect(page.getByRole('table', { name: 'Demo identity records' })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Synthetic security events' })).toBeVisible();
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
