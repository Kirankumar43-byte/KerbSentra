import { expect, test } from './fixtures';

test('renders the upgraded console and keeps the selected theme across navigation', async ({
  seedSession,
  page,
}) => {
  await seedSession();
  await page.goto('/dashboard');

  await expect(page.getByRole('heading', { name: 'Event volume' })).toBeVisible();
  await expect(page.getByRole('group', { name: 'Filter by severity' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'System health' })).toBeVisible();

  await page.keyboard.press('Control+k');
  await expect(page.getByRole('dialog', { name: 'Search console' })).toBeVisible();
  await page.keyboard.press('Escape');

  await page.getByRole('button', { name: 'Demo mode' }).click();
  await expect(page.getByText('Synthetic relationship map')).toBeVisible();
  await expect(
    page.getByRole('img', {
      name: 'Synthetic relationship map of demo identities, endpoints, and alerts',
    }),
  ).toBeVisible();

  await page.getByRole('button', { name: 'Switch to light theme' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  expect(
    await page.evaluate(() =>
      getComputedStyle(document.documentElement).getPropertyValue('--canvas').trim(),
    ),
  ).toBe('#f4f7fb');
  await expect(page.getByRole('heading', { name: 'Event volume' })).toBeVisible();

  await page.goto('/system-health');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(
    page.getByTestId('app-content').getByRole('heading', { name: 'System health' }),
  ).toBeVisible();
});

test('keeps console navigation usable on mobile', async ({ seedSession, page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await seedSession();
  await page.goto('/dashboard');

  await page.getByRole('button', { name: 'Open navigation' }).click();
  await expect(page.getByRole('dialog', { name: 'Navigation' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Primary navigation' })).toBeVisible();
});
