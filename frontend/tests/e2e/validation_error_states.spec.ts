import { test, expect } from '@playwright/test';

test.describe('Validation & Error States (Layer 1 & 4)', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/v1/auth/login', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          access_token: 'mock-jwt-token',
          token_type: 'bearer',
          username: 'commander',
          role: 'IncidentResponder',
          expires_in_minutes: 1440,
        }),
      });
    });

    await page.route('**/api/v1/health', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'healthy', service: 'AI IncidentOps API', version: '1.0.0' }),
      });
    });

    await page.route('**/api/v1/incidents', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([]),
      });
    });
  });

  test('should display clear error banner and avoid [object Object] on API validation rejection', async ({
    page,
  }) => {
    // Mock 422 validation failure on alert creation
    await page.route('**/api/v1/incidents/alert', async (route) => {
      await route.fulfill({
        status: 422,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: [
            { loc: ['body', 'service'], msg: 'Service identifier is required and cannot be empty' },
          ],
        }),
      });
    });

    await page.goto('/');

    // Navigate to Incidents (management) tab
    await page.locator('nav button:has-text("Incidents")').click();

    // Verify Management page loaded
    await expect(page.locator('text=Ingest Production Alert').first()).toBeVisible();

    // Submit alert form
    const submitButton = page.locator('button:has-text("Ingest Alert to War-Room")');
    await expect(submitButton).toBeVisible();
    await submitButton.click();

    // Verify error banner appears
    const errorBanner = page.locator('div.bg-red-950\\/80');
    await expect(errorBanner).toBeVisible();

    // Verify error message is human-readable and does NOT contain "[object Object]"
    const errorText = await errorBanner.innerText();
    expect(errorText).not.toContain('[object Object]');
    expect(errorText.toLowerCase()).toContain('service');

    // Click dismiss button '✕'
    await errorBanner.locator('button:has-text("✕")').click();

    // Verify error banner is dismissed
    await expect(errorBanner).not.toBeVisible();
  });
});
