import { test, expect } from '@playwright/test';

test.describe('Role-Dependent Access Control (RBAC) & Safety Gates (Layer 6 & 1)', () => {
  const mockIncident = {
    incident_id: 'INC-RBAC-001',
    service: 'payment-api',
    symptom: 'Database deadlock',
    severity: 'critical',
    status: 'investigating',
    created_at: new Date().toISOString(),
    description: 'PostgreSQL deadlocks.',
    evidence: [],
    mitigation_proposals: [],
    decision: {
      incident_id: 'INC-RBAC-001',
      likely_root_cause: 'Deadlocks',
      root_cause_evidence: [],
      mitigation_decision: 'restart',
      target_service: 'postgres',
      decision_reason: 'Restart to clear deadlocks',
      decision_status: 'recommended',
      incident_status: 'mitigating',
      confidence: 0.95,
      escalation_required: false,
    },
    status_updates: [],
    timeline: [],
    escalation_status: 'none',
  };

  test('should update active persona in Settings and enforce RBAC safety gate', async ({ page }) => {
    await page.route('**/api/v1/auth/login', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          access_token: 'mock-jwt-token',
          token_type: 'bearer',
          username: 'stakeholder',
          role: 'Stakeholder',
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
        body: JSON.stringify([mockIncident]),
      });
    });

    await page.route('**/api/v1/incidents/INC-RBAC-001', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockIncident),
      });
    });

    // Mock 403 Forbidden when Stakeholder attempts to approve mitigation
    await page.route('**/api/v1/incidents/INC-RBAC-001/approve', async (route) => {
      await route.fulfill({
        status: 403,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: "Access denied: User role 'Stakeholder' lacks permission. Required: ['Administrator', 'IncidentResponder']",
        }),
      });
    });

    await page.goto('/');

    // 1. Verify initial role in Navbar
    await expect(page.locator('span:has-text("IncidentResponder")').first()).toBeVisible();

    // 2. Navigate to Settings & RBAC tab
    await page.locator('nav button:has-text("Settings & RBAC")').click();
    await expect(page.locator('text=Settings & Access Management (RBAC)').first()).toBeVisible();

    // 3. Switch persona to Read-only Stakeholder
    const stakeholderCard = page.locator('div:has-text("Read-only Stakeholder")').last();
    await stakeholderCard.click();

    // 4. Verify active role badge updates in Navbar to Stakeholder
    await expect(page.locator('span:has-text("Stakeholder")').first()).toBeVisible();

    // 5. Navigate to Decision tab
    await page.locator('nav button:has-text("Decision")').click();
    await expect(page.locator('text=Mitigation Governance & Safety').first()).toBeVisible();

    // 6. Attempt to trigger Approve Mitigation as Stakeholder
    const approveButton = page.locator('button:has-text("Approve & Execute Mitigation")');
    await expect(approveButton).toBeVisible();
    await approveButton.click();

    // 7. Verify RBAC safety violation banner is displayed
    const errorBanner = page.locator('div.bg-red-950\\/80');
    await expect(errorBanner).toBeVisible();
    const errorText = await errorBanner.innerText();
    expect(errorText).toContain('Access denied');
    expect(errorText).toContain('Stakeholder');
  });
});
