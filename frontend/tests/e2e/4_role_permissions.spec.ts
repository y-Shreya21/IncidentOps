import { test, expect } from '@playwright/test';
import { setupApiRoutes, createMockIncident } from './fixtures/test-fixtures';

test.describe('Scenario 4: Authentication & Role Permissions (RBAC)', () => {
  const mockIncident = createMockIncident({
    incidentId: 'INC-RBAC-001',
    service: 'payment-api',
    symptom: 'Deadlock cascade',
    severity: 'critical',
    status: 'investigating',
    confidence: 0.95,
  });

  test('should enforce RBAC safety gates when switching from Responder to Stakeholder', async ({
    page,
  }) => {
    // Setup initial routes with Responder credentials
    await setupApiRoutes(page, { incidents: [mockIncident], role: 'IncidentResponder' });

    // Mock 403 Forbidden on mitigation approval when user has Stakeholder role
    await page.route('**/api/v1/incidents/INC-RBAC-001/approve', async (route) => {
      const headers = route.request().headers();
      const authHeader = headers['authorization'] || '';

      // If token is for stakeholder role, reject with 403
      if (authHeader.includes('stakeholder')) {
        await route.fulfill({
          status: 403,
          contentType: 'application/json',
          body: JSON.stringify({
            detail: "Role 'Stakeholder' is not authorized to approve mitigations",
          }),
        });
      } else {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'success', incident_id: 'INC-RBAC-001' }),
        });
      }
    });

    await page.goto('/');

    // 1. Initial State: Verify default persona badge is 'IncidentResponder'
    await expect(page.locator('span:has-text("IncidentResponder")').first()).toBeVisible();

    // 2. Navigate to Settings & RBAC tab
    await page.getByRole('button', { name: 'Settings & RBAC' }).click();
    await expect(page.getByText('Security & RBAC Matrix')).toBeVisible();

    // 3. Switch active persona to Stakeholder (read-only observer)
    const stakeholderRadio = page.locator('input[value="Stakeholder"]');
    await stakeholderRadio.check();

    // 4. Verify navbar badge dynamically updates to Stakeholder
    await expect(page.locator('span:has-text("Stakeholder")').first()).toBeVisible();

    // 5. Navigate to Decision tab
    await page.getByRole('button', { name: 'Decision' }).click();
    await expect(page.getByText('Human-in-the-Loop Safety Gate')).toBeVisible();

    // 6. Attempt to trigger mitigation approval as Stakeholder
    const approveButton = page.locator('button:has-text("Approve & Execute Mitigation")');
    await expect(approveButton).toBeVisible();
    await approveButton.click();

    // 7. Verify RBAC safety rejection banner renders cleanly without [object Object]
    await expect(
      page.locator('text=Role \'Stakeholder\' is not authorized to approve mitigations').first()
    ).toBeVisible();

    // 8. Dismiss the error banner
    const dismissButton = page.locator('button:has-text("✕")');
    await dismissButton.click();
    await expect(
      page.locator('text=Role \'Stakeholder\' is not authorized to approve mitigations')
    ).not.toBeVisible();

    // 9. Switch persona to Administrator and execute approval
    await page.getByRole('button', { name: 'Settings & RBAC' }).click();
    const adminRadio = page.locator('input[value="Administrator"]');
    await adminRadio.check();
    await expect(page.locator('span:has-text("Administrator")').first()).toBeVisible();

    await page.getByRole('button', { name: 'Decision' }).click();
    await approveButton.click();

    // 10. Verify approval succeeds and success banner displays
    await expect(
      page.locator('text=Mitigation [RESTART] on postgres executed').first()
    ).toBeVisible();
  });

  test('should gracefully handle authentication errors without UI crash', async ({ page }) => {
    // Setup login to fail with 401
    await setupApiRoutes(page, { loginSuccess: false });
    await page.goto('/');

    // Verify dashboard remains functional and renders without crashing
    await expect(page.locator('text=AI IncidentOps').first()).toBeVisible();
  });
});
