import { test, expect } from '@playwright/test';

test.describe('Incident Investigation & Multi-Agent War-Room Workflow (Layer 3 & 5)', () => {
  const mockIncident = {
    incident_id: 'INC-E2E-001',
    service: 'payment-api',
    symptom: 'HTTP 500 database pool exhaustion',
    severity: 'critical',
    status: 'investigating',
    created_at: new Date().toISOString(),
    description: 'PostgreSQL connection exhaustion in transaction checkout pipeline.',
    evidence: [
      {
        evidence_id: 'LOG-001-001',
        agent: 'Logs Agent',
        finding: 'psycopg2.OperationalError: connection timeout to db',
        service: 'payment-api',
        evidence_source: 'logs/payment-api.log',
        evidence_timestamp: new Date().toISOString(),
        raw_data: { error_code: '57P01' },
      },
      {
        evidence_id: 'DEP-001-001',
        agent: 'Dependency Agent',
        finding: 'postgres downstream database connection pool at 100% saturation',
        service: 'postgres',
        evidence_source: 'probes/postgres_health',
        evidence_timestamp: new Date().toISOString(),
        raw_data: { status: 'unhealthy' },
      },
    ],
    mitigation_proposals: [
      {
        proposal_id: 'PROP-001-001',
        agent: 'Mitigation Agent',
        proposed_action: 'restart',
        target_service: 'postgres',
        reason: 'Restart database worker processes to clear leaked connections.',
        supporting_evidence: ['LOG-001-001', 'DEP-001-001'],
        risk_level: 'low',
      },
    ],
    decision: {
      incident_id: 'INC-E2E-001',
      likely_root_cause: 'PostgreSQL connection pool exhaustion',
      root_cause_evidence: ['LOG-001-001', 'DEP-001-001'],
      mitigation_decision: 'restart',
      target_service: 'postgres',
      decision_reason: 'Correlated log timeout with pool saturation probe.',
      decision_status: 'recommended',
      incident_status: 'mitigating',
      confidence: 0.92,
      escalation_required: false,
    },
    status_updates: [],
    timeline: [],
    escalation_status: 'none',
  };

  test('should trigger fault simulation and navigate to war-room with agent findings and confidence score', async ({
    page,
  }) => {
    let simulationTriggered = false;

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
        body: JSON.stringify(simulationTriggered ? [mockIncident] : []),
      });
    });

    await page.route('**/api/v1/incidents/INC-E2E-001', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockIncident),
      });
    });

    await page.route('**/api/v1/simulate/db_failure?auto_respond=true', async (route) => {
      simulationTriggered = true;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          scenario: 'db_failure',
          postmortem: { incident_id: 'INC-E2E-001', affected_service: 'payment-api' },
        }),
      });
    });

    await page.goto('/');

    // Verify initial overview page is visible
    await expect(page.locator('text=Quick Failure Scenario Simulator').first()).toBeVisible();

    // Trigger Scenario A: DB Outage simulation
    const dbSimulateButton = page.locator('button:has-text("Scenario A: DB Outage")');
    await expect(dbSimulateButton).toBeVisible();
    await dbSimulateButton.click();

    // Verify automatic transition to the Agent War-Room tab
    await expect(page.locator('text=Multi-Agent Operations Room').first()).toBeVisible();

    // Verify incident ID and agent synchronization badge
    await expect(page.locator('span:has-text("INC-E2E-001")').first()).toBeVisible();
    await expect(page.locator('text=All 6 Agents Synchronized')).toBeVisible();
    await expect(page.locator('text=Logs Agent').first()).toBeVisible();

    // Verify Agent investigation findings are displayed
    await expect(page.locator('text=LOG-001-001').first()).toBeVisible();
    await expect(page.locator('text=psycopg2.OperationalError').first()).toBeVisible();
    await expect(page.locator('text=DEP-001-001').first()).toBeVisible();

    // Navigate to Decision tab
    await page.locator('nav button:has-text("Decision")').click();

    // Verify Commander Decision page renders root cause and 92% confidence
    await expect(page.locator('text=92%').first()).toBeVisible();
    await expect(page.locator('text=PostgreSQL connection pool exhaustion').first()).toBeVisible();
    await expect(page.locator('text=RESTART').first()).toBeVisible();
  });
});
