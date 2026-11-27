import { test, expect } from '@playwright/test';

test.describe('Dashboard Loading & Core Presentation (Layer 1)', () => {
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

  test('should load the dashboard with header branding, tabs, and status indicators', async ({ page }) => {
    await page.goto('/');

    // 1. Verify main application header branding
    await expect(page.locator('text=AI IncidentOps').first()).toBeVisible();
    await expect(page.locator('text=Autonomous Multi-Agent Incident Response').first()).toBeVisible();

    // 2. Verify all primary navigation tabs exist in Navbar
    const expectedTabs = [
      'Overview',
      'Incidents',
      'Agent War-Room',
      'Blackboard',
      'Decision',
      'Timeline',
      'Postmortem',
      'Settings & RBAC',
    ];

    for (const tabName of expectedTabs) {
      await expect(page.locator(`nav button:has-text("${tabName}")`)).toBeVisible();
    }

    // 3. Verify active role badge is displayed in Navbar
    await expect(page.locator('span:has-text("IncidentResponder")').first()).toBeVisible();

    // 4. Verify system overview metrics cards render
    await expect(page.locator('text=Active Incidents').first()).toBeVisible();
    await expect(page.locator('text=Critical Outages').first()).toBeVisible();
    await expect(page.locator('text=Quick Failure Scenario Simulator').first()).toBeVisible();
  });
});
