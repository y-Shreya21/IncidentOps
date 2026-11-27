import { test, expect } from '@playwright/test';
import { setupApiRoutes, createMockIncident } from './fixtures/test-fixtures';

test.describe('Scenario 2: Incident List & Empty/Loading States', () => {
  test('should display empty state message when no incidents are present', async ({ page }) => {
    await setupApiRoutes(page, { incidents: [] });
    await page.goto('/');

    // 1. Verify empty state message on Overview Page
    await expect(page.getByText('No incidents recorded').first()).toBeVisible();

    // 2. Navigate to Incidents management tab
    await page.getByRole('button', { name: 'Incidents' }).click();

    // 3. Verify empty state message in Incident Registry table
    await expect(
      page.getByText('No incidents recorded or matching current filters.').first()
    ).toBeVisible();
  });

  test('should render incident list data accurately across Overview and Registry', async ({
    page,
  }) => {
    const mockIncident1 = createMockIncident({
      incidentId: 'INC-LIST-001',
      service: 'payment-api',
      symptom: 'Database pool exhaustion 500',
      severity: 'critical',
      status: 'investigating',
    });

    const mockIncident2 = createMockIncident({
      incidentId: 'INC-LIST-002',
      service: 'auth-service',
      symptom: 'OAuth token verification timeout',
      severity: 'high',
      status: 'mitigating',
    });

    await setupApiRoutes(page, { incidents: [mockIncident1, mockIncident2] });
    await page.goto('/');

    // 1. Verify KPI metrics reactively update based on loaded incidents
    await expect(page.locator('text=Active Incidents').first()).toBeVisible();
    await expect(page.locator('text=Critical Outages').first()).toBeVisible();

    // 2. Verify recent incident table on Overview renders loaded incidents
    await expect(page.locator('td:has-text("INC-LIST-001")')).toBeVisible();
    await expect(page.locator('td:has-text("INC-LIST-002")')).toBeVisible();
    await expect(page.locator('td:has-text("payment-api")').first()).toBeVisible();
    await expect(page.locator('td:has-text("auth-service")').first()).toBeVisible();

    // 3. Navigate to Incidents management tab
    await page.getByRole('button', { name: 'Incidents' }).click();
    await expect(page.getByText('Incident Registry')).toBeVisible();

    // 4. Verify Incident Registry displays both incidents with correct severity badges
    await expect(page.locator('td:has-text("INC-LIST-001")')).toBeVisible();
    await expect(page.locator('td:has-text("INC-LIST-002")')).toBeVisible();
    await expect(page.locator('span:has-text("CRITICAL")').first()).toBeVisible();
    await expect(page.locator('span:has-text("HIGH")').first()).toBeVisible();
  });

  test('should filter incident list by search term and dropdown selectors', async ({ page }) => {
    const mockIncident1 = createMockIncident({
      incidentId: 'INC-SEARCH-01',
      service: 'payment-api',
      symptom: 'Deadlock in checkout',
      severity: 'critical',
      status: 'investigating',
    });

    const mockIncident2 = createMockIncident({
      incidentId: 'INC-SEARCH-02',
      service: 'auth-service',
      symptom: 'High CPU spike',
      severity: 'high',
      status: 'mitigating',
    });

    await setupApiRoutes(page, { incidents: [mockIncident1, mockIncident2] });
    await page.goto('/');
    await page.getByRole('button', { name: 'Incidents' }).click();

    // 1. Search for 'payment-api' in the search box
    const searchInput = page.getByPlaceholder('Search incidents...');
    await searchInput.fill('payment');

    // Verify only INC-SEARCH-01 remains visible
    await expect(page.locator('td:has-text("INC-SEARCH-01")')).toBeVisible();
    await expect(page.locator('td:has-text("INC-SEARCH-02")')).not.toBeVisible();

    // 2. Clear search and filter by severity: select 'High'
    await searchInput.fill('');
    const severitySelect = page.locator('select:has(option[value="all"])').first();
    await severitySelect.selectOption('high');

    // Verify only INC-SEARCH-02 remains visible
    await expect(page.locator('td:has-text("INC-SEARCH-02")')).toBeVisible();
    await expect(page.locator('td:has-text("INC-SEARCH-01")')).not.toBeVisible();

    // 3. Search for a non-existent incident
    await searchInput.fill('non-existent-service-query');
    await expect(page.locator('td:has-text("INC-SEARCH-01")')).not.toBeVisible();
    await expect(page.locator('td:has-text("INC-SEARCH-02")')).not.toBeVisible();
    await expect(
      page.getByText('No incidents recorded or matching current filters.')
    ).toBeVisible();
  });
});
