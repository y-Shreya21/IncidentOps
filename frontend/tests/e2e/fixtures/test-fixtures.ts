import { Page } from '@playwright/test';

export interface MockIncidentOptions {
  incidentId?: string;
  service?: string;
  symptom?: string;
  severity?: 'critical' | 'high' | 'medium' | 'low';
  status?: string;
  confidence?: number;
}

export function createMockIncident(options: MockIncidentOptions = {}) {
  const incidentId = options.incidentId || 'INC-E2E-101';
  const service = options.service || 'payment-api';
  const symptom = options.symptom || 'HTTP 500 database pool exhaustion';
  const severity = options.severity || 'critical';
  const status = options.status || 'investigating';
  const confidence = options.confidence !== undefined ? options.confidence : 0.92;

  return {
    incident_id: incidentId,
    service: service,
    symptom: symptom,
    severity: severity,
    status: status,
    created_at: new Date().toISOString(),
    description: `Production outage on ${service}: ${symptom}`,
    evidence: [
      {
        evidence_id: `${incidentId}-EV-01`,
        agent: 'Logs Agent',
        finding: 'psycopg2.OperationalError: connection pool exhausted across 50 worker threads',
        service: service,
        evidence_source: `logs/${service}.log`,
        evidence_timestamp: new Date().toISOString(),
        raw_data: { error_code: '57P01', active_connections: 50 },
      },
      {
        evidence_id: `${incidentId}-EV-02`,
        agent: 'Dependency Agent',
        finding: 'postgres downstream database connection pool at 100% saturation',
        service: 'postgres',
        evidence_source: 'probes/postgres_health',
        evidence_timestamp: new Date().toISOString(),
        raw_data: { status: 'unhealthy', latency_ms: 5400 },
      },
    ],
    mitigation_proposals: [
      {
        proposal_id: `${incidentId}-PROP-01`,
        agent: 'Mitigation Agent',
        proposed_action: 'restart',
        target_service: 'postgres',
        reason: 'Restart database worker pool to drop idle leaked sessions.',
        supporting_evidence: [`${incidentId}-EV-01`, `${incidentId}-EV-02`],
        risk_level: 'low',
      },
    ],
    decision: {
      incident_id: incidentId,
      likely_root_cause: 'PostgreSQL connection pool exhaustion caused by unclosed connection leak.',
      root_cause_evidence: [`${incidentId}-EV-01`, `${incidentId}-EV-02`],
      mitigation_decision: 'restart',
      target_service: 'postgres',
      decision_reason: 'Correlated log errors with saturated health probe.',
      decision_status: 'recommended',
      incident_status: 'mitigating',
      confidence: confidence,
      escalation_required: confidence <= 0.35,
    },
    status_updates: [
      {
        incident_id: incidentId,
        update_text: 'Incident Commander convened war-room with all 6 agents.',
        author: 'Incident Commander',
        timestamp: new Date().toISOString(),
      },
    ],
    timeline: [
      {
        event_id: 1,
        incident_id: incidentId,
        agent: 'Alert Agent',
        action: 'Ingest and classify production alert',
        timestamp: new Date().toISOString(),
      },
      {
        event_id: 2,
        incident_id: incidentId,
        agent: 'Incident Commander',
        action: 'Formulate mitigation strategy',
        timestamp: new Date().toISOString(),
      },
    ],
    escalation_status: confidence <= 0.35 ? 'escalated' : 'none',
  };
}

export interface SetupApiOptions {
  incidents?: any[];
  role?: string;
  username?: string;
  loginSuccess?: boolean;
}

/**
 * Configure standard API routes for deterministic, isolated browser testing.
 */
export async function setupApiRoutes(page: Page, options: SetupApiOptions = {}) {
  const incidents = options.incidents !== undefined ? options.incidents : [];
  const role = options.role || 'IncidentResponder';
  const username = options.username || 'commander';
  const loginSuccess = options.loginSuccess !== undefined ? options.loginSuccess : true;

  // Health endpoint
  await page.route('**/api/v1/health', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ status: 'healthy', service: 'AI IncidentOps API', version: '1.0.0' }),
    });
  });

  // Auth login endpoint
  await page.route('**/api/v1/auth/login', async (route) => {
    if (!loginSuccess) {
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Invalid username or password' }),
      });
      return;
    }

    let reqUsername = username;
    let reqRole = role;
    try {
      const postData = route.request().postDataJSON();
      if (postData?.username) {
        reqUsername = postData.username;
        if (reqUsername === 'admin') reqRole = 'Administrator';
        else if (reqUsername === 'stakeholder') reqRole = 'Stakeholder';
        else if (reqUsername === 'sre') reqRole = 'SREEngineer';
        else reqRole = 'IncidentResponder';
      }
    } catch {
      // keep default fallback
    }

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        access_token: `mock-jwt-token-for-${reqRole.toLowerCase()}`,
        token_type: 'bearer',
        username: reqUsername,
        role: reqRole,
        expires_in_minutes: 1440,
      }),
    });
  });

  // Incidents listing
  await page.route('**/api/v1/incidents', async (route) => {
    if (route.request().method() === 'GET') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(incidents),
      });
    } else {
      await route.continue();
    }
  });
}
