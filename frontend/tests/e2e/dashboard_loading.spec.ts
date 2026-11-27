import { test, expect } from '@playwright/test';

test.describe('Dashboard Loading & Core Presentation (Layer 1)', () => {
  test.beforeEach(async ({ page }) => {
    // Mock health check and empty incidents for initial clean boot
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

  test('should load the dashboard with header branding, tabs, and status indicators', async ({ page }) => {
    await page.goto('/');

    // 1. Verify main application header branding
    await expect(page.locator('text=AI IncidentOps').first()).toBeVisible();
    await expect(page.locator('text=Autonomous Multi-Agent War-Room').first()).toBeVisible();

    // 2. Verify all primary navigation tabs exist
    const expectedTabs = [
      'Overview',
      'Management',
      'Agent War-Room',
      'Blackboard',
      'Commander Decision',
      'Timeline',
      'Postmortem',
      'Settings & RBAC',
    ];

    for (const tabName of expectedTabs) {
      await expect(page.locator(`button:has-text("${tabName}")`)).toBeVisible();
    }

    // 3. Verify default active role badge is displayed in Navbar
    await expect(page.locator('text=IncidentResponder')).toBeVisible();

    // 4. Verify system health indicator is active
    await expect(page.locator('text=API ONLINE')).toBeVisible();

    // 5. Verify system overview metrics cards render
    await expect(page.locator('text=Active Incidents')).toBeVisible();
    await expect(page.locator('text=Autonomous Mitigations')).toBeVisible();
  });
});
