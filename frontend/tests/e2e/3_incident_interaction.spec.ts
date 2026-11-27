import { test, expect } from '@playwright/test';
import { setupApiRoutes, createMockIncident } from './fixtures/test-fixtures';

test.describe('Scenario 3: Incident Interaction & Multi-Agent Details Inspection', () => {
  const mockIncident = createMockIncident({
    incidentId: 'INC-INTERACT-001',
    service: 'payment-api',
    symptom: 'HTTP 500 database pool exhaustion',
    severity: 'critical',
    status: 'investigating',
    confidence: 0.92,
  });

  test('should open an incident from the table and inspect multi-agent war-room findings', async ({
    page,
  }) => {
    await setupApiRoutes(page, { incidents: [mockIncident] });
    await page.goto('/');

    // 1. Verify incident row exists on Overview and click 'View War-Room'
    const viewButton = page.getByRole('button', { name: 'View War-Room' }).first();
    await expect(viewButton).toBeVisible();
    await viewButton.click();

    // 2. Verify active tab switches to Agent War-Room and incident banner displays correct details
    await expect(page.locator('span:has-text("INC-INTERACT-001")').first()).toBeVisible();
    await expect(page.locator('p:has-text("Service:")')).toContainText('payment-api');

    // 3. Verify Agent cards appear in War-Room
    await expect(page.getByText('Alert Agent').first()).toBeVisible();
    await expect(page.getByText('Logs Agent').first()).toBeVisible();
    await expect(page.getByText('Dependency Agent').first()).toBeVisible();
    await expect(page.getByText('Mitigation Agent').first()).toBeVisible();
    await expect(page.getByText('Incident Commander').first()).toBeVisible();

    // 4. Verify specific agent findings are rendered
    await expect(
      page.getByText('psycopg2.OperationalError: connection pool exhausted').first()
    ).toBeVisible();
    await expect(
      page.getByText('postgres downstream database connection pool at 100% saturation').first()
    ).toBeVisible();

    // 5. Verify Incident Commander findings and calculated confidence in War-Room
    await expect(page.getByText('Incident Commander').first()).toBeVisible();
    await expect(
      page.locator('text=PostgreSQL connection pool exhaustion caused by unclosed connection leak').first()
    ).toBeVisible();
    await expect(page.locator('text=Confidence: 92%').first()).toBeVisible();

    // 6. Navigate to Decision tab to inspect human-in-the-loop mitigation details
    await page.getByRole('button', { name: 'Decision' }).click();
    await expect(page.getByText('Human Operator Confirmation (Safety Gate)')).toBeVisible();
    await expect(page.getByText('Probable Root Cause Assessment')).toBeVisible();
    await expect(page.getByText('Mitigation Governance & Safety')).toBeVisible();
    await expect(page.locator('button:has-text("Approve & Execute Mitigation")')).toBeVisible();
    await expect(page.locator('button:has-text("Escalate to Senior SRE")')).toBeVisible();

    // 7. Navigate to Blackboard tab to verify evidence items
    await page.getByRole('button', { name: 'Blackboard' }).click();
    await expect(page.getByText('Posted Evidence Registry')).toBeVisible();
    await expect(page.locator('text=INC-INTERACT-001-EV-01').first()).toBeVisible();
  });
});
