import { test, expect } from '@playwright/test';
import { setupApiRoutes } from './fixtures/test-fixtures';

test.describe('Scenario 1: Dashboard Rendering & Essential Elements', () => {
  test.beforeEach(async ({ page }) => {
    await setupApiRoutes(page, { incidents: [] });
  });

  test('should load the dashboard and display all essential layout elements', async ({ page }) => {
    await page.goto('/');

    // 1. Verify main application header branding
    await expect(page.locator('text=AI IncidentOps').first()).toBeVisible();
    await expect(
      page.locator('text=Autonomous Multi-Agent Incident Response').first()
    ).toBeVisible();

    // 2. Verify all primary navigation tabs are rendered and accessible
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
      const tabButton = page.getByRole('button', { name: tabName });
      await expect(tabButton).toBeVisible();
    }

    // 3. Verify active role badge is displayed in Navbar with default persona
    await expect(page.locator('span:has-text("IncidentResponder")').first()).toBeVisible();

    // 4. Verify system KPI metrics cards are rendered on Overview
    await expect(page.getByText('Active Incidents').first()).toBeVisible();
    await expect(page.getByText('Critical Outages').first()).toBeVisible();
    await expect(page.getByText('High Severity').first()).toBeVisible();
    await expect(page.getByText('Escalated to SRE').first()).toBeVisible();

    // 5. Verify Monitored Service Topology section and service cards
    await expect(page.getByText('Monitored Service Topology').first()).toBeVisible();
    const monitoredServices = ['payment-api', 'frontend', 'auth-service', 'postgres'];
    for (const service of monitoredServices) {
      await expect(page.locator(`span:has-text("${service}")`).first()).toBeVisible();
    }

    // 6. Verify Quick Failure Scenario Simulator section with all 4 triggers
    await expect(page.getByText('Quick Failure Scenario Simulator').first()).toBeVisible();
    await expect(page.getByText('Scenario A: DB Outage').first()).toBeVisible();
    await expect(page.getByText('Scenario B: Bad Release').first()).toBeVisible();
    await expect(page.getByText('Scenario C: High CPU').first()).toBeVisible();
    await expect(page.getByText('Scenario D: Vague Blip').first()).toBeVisible();

    // 7. Verify footer branding
    await expect(page.locator('footer')).toContainText('AI IncidentOps');
  });
});
