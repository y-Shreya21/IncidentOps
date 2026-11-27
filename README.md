# AI IncidentOps: Autonomous Multi-Agent IT Incident Response War-Room

An autonomous, evidence-driven multi-agent incident response system designed to simulate an enterprise SRE war-room. Built on the **Blackboard Architecture** with **Microsoft Semantic Kernel / Agent Framework**, specialized agents collaborate asynchronously to ingest alerts, extract real log error patterns, probe dependency health topologies, match mitigation runbooks, enforce strict evidence validation, and compile postmortem reports.

---

## 1. Agent Roster & Responsibilities

The system consists of six specialized agents, each existing in its own Python module:

1. **Alert Agent (`agents/alert_agent.py`)**: Ingests incoming alerts, validates required schema fields, normalizes severity (`critical`, `high`, `medium`, `low`), enriches alerts with service ownership/tier metadata from the service registry, and initializes the incident on the Blackboard.
2. **Logs Agent (`agents/logs_agent.py`)**: Retrieves recent application logs from disk/containers for the affected service, executes deterministic regex pattern analysis (database timeouts, deployment stack traces, CPU saturation), and posts grounded `EvidenceItem` records with source filenames and timestamps.
3. **Dependency Agent (`agents/dependency_agent.py`)**: Traverses service dependency graphs from the topology registry, queries live HTTP health probes or simulated runtime state files, and posts dependency health evidence (`healthy` vs. `unhealthy`).
4. **Mitigation Agent (`agents/mitigation_agent.py`)**: Queries the operational runbook library based on detected log error signatures and symptoms, evaluates action preconditions and safety risks (`low`, `medium`, `high`), and posts `MitigationProposal` records.
5. **Incident Commander (`agents/incident_commander.py`)**: Final decision-making authority. Strictly cross-validates that every cited evidence ID exists on the Blackboard, calculates confidence scores, determines the probable root cause, issues binding mitigation recommendations, and triggers safe escalations.
6. **Communication Agent (`agents/communication_agent.py`)**: Formulates stakeholder status-page broadcasts grounded in confirmed Blackboard facts without making premature restoration claims.

---

## 2. Architecture & Blackboard Pattern

AI IncidentOps implements the **Blackboard Architectural Pattern** (`core/incident_board.py`). Rather than point-to-point peer agent messaging ($O(N^2)$ communication complexity), all agents communicate through a central, shared incident board backed by persistent storage and an append-only event log.

### Why Blackboard Fits IT Incident Response:
- **Single Source of Truth**: All agents share a consistent, synchronized view of incident telemetry, preventing conflicting local states.
- **Concurrent Execution**: Logs Agent and Dependency Agent execute in parallel via `asyncio.gather()`, posting findings independently without needing direct awareness of each other.
- **Evidence Traceability & Non-Hallucination**: The Incident Commander is constrained to make decisions exclusively using evidence IDs already registered on the Blackboard.
- **Immutable Audit Trail**: State transitions generate monotonic `TimelineEvent` records (`EVT-001`), ensuring full forensic auditability.

```
Incoming Alert ──► Alert Agent ──► [ SHARED BLACKBOARD ] ◄──► PostgreSQL / SQLite
                                          │
                  ┌───────────────────────┴───────────────────────┐
                  ▼                                               ▼
         Logs Agent (Parallel)                          Dependency Agent (Parallel)
                  │                                               │
                  └───────────────────────┬───────────────────────┘
                                          ▼
                               Mitigation Agent (Runbooks)
                                          ▼
                         Incident Commander (Evidence Validation)
                                          ▼
                        Communication Agent (Status Broadcasts)
```

---

## 3. Inventory of Agent Tools

Every working agent implements genuine Python tools registered via Semantic Kernel `@kernel_function`:

| Agent | Python Tool Name | File Location | Purpose & Operation |
|---|---|---|---|
| **Alert Agent** | `validate_alert()` | `tools/alert_tools.py` | Validates schema fields; normalizes severity ratings. |
| **Alert Agent** | `lookup_service_metadata()` | `tools/alert_tools.py` | Queries service registry for tier, owner, and endpoints. |
| **Logs Agent** | `retrieve_recent_logs()` | `tools/log_tools.py` | Reads actual log lines from disk/container for the target service. |
| **Logs Agent** | `analyze_log_patterns()` | `tools/log_tools.py` | Regex pattern matching for database timeouts, crashes, and 5xx errors. |
| **Dependency Agent** | `retrieve_service_dependencies()` | `tools/dependency_tools.py` | Traverses dependency graph from `service_registry.json`. |
| **Dependency Agent** | `check_service_health()` | `tools/dependency_tools.py` | Probes live HTTP health endpoints or runtime simulation state. |
| **Mitigation Agent** | `retrieve_runbook()` | `tools/mitigation_tools.py` | Scans runbook catalog for matching remediation procedures. |
| **Mitigation Agent** | `evaluate_mitigation_preconditions()` | `tools/mitigation_tools.py` | Validates preconditions and risk levels against system evidence. |
| **Incident Commander** | `validate_evidence()` | `tools/commander_tools.py` | Cross-checks cited evidence IDs against actual Blackboard entries. |
| **Incident Commander** | `record_incident_decision()` | `tools/commander_tools.py` | Stores validated root cause, recommendation, and confidence score. |
| **Communication Agent** | `retrieve_status_template()` | `tools/communication_tools.py` | Fetches stakeholder templates based on severity and lifecycle status. |
| **Communication Agent** | `generate_status_update()` | `tools/communication_tools.py` | Builds verified status-page update avoiding false restoration claims. |

---

## 4. Quality Engineering, SDET & Testing Architecture

AI IncidentOps includes an enterprise-grade automated testing pyramid covering unit, API, integration, defect demonstration, and browser E2E layers:

```
                      ▲
                     / \
                    /   \     4 Playwright E2E Browser Specs
                   / E2E \    (Dashboard Loading, Workflow, Validation, RBAC)
                  /───────\
                 /         \  33 API & RBAC Matrix Tests
                /    API    \ (Auth, RBAC, Boundaries, Metrics, Errors)
               /─────────────\
              /               \ 57 Unit & Scenario Tests
             /   Unit & Integr \ (Schemas, 12 Tools, Logger, Board, Failures)
            /───────────────────\
```

### Test Suite Structure
```
tests/
├── conftest.py                              # Global fixtures (isolated DB, tokens, clients)
├── api/
│   ├── test_auth_api.py                     # Login, token decoding, expired/malformed token handling
│   ├── test_rbac_api.py                     # Role permission matrix across all 4 personas
│   ├── test_validation_api.py               # Pydantic request payload validation & boundary tests
│   ├── test_incidents_api.py                # Full lifecycle, timeline, agent inspection, reports
│   ├── test_confidence_escalation_api.py    # Confidence boundary tests (<, ==, > 0.35, edge cases)
│   ├── test_metrics_api.py                  # Prometheus scrape validation & idempotency
│   ├── test_error_handling_api.py           # 404, 400, no internal leak / stack trace validation
│   └── test_auth_bypass_defect.py           # Phase 4 P0 defect demonstration & resolution test
├── unit/
│   ├── test_schemas.py                      # Pydantic models, default factories, field validators
│   ├── test_tools_unit.py                   # Unit tests for all 12 tools across the 6 agents
│   ├── test_event_logger_unit.py            # Monotonic sequence, append-only immutability
│   ├── test_incident_board_unit.py          # Thread safety, concurrent writes, SQLite integrity
│   └── test_reliability_and_cache.py       # Idempotency, exponential backoff, structured logging
└── [integration scenario tests]
    ├── test_agent_failure.py                # Tool failure & graceful degradation
    ├── test_database_failure.py             # Scenario A: DB timeout & restart
    ├── test_deployment_failure.py           # Scenario B: Bad deployment & rollback
    ├── test_high_cpu.py                     # Scenario C: CPU lock & thread clearing
    └── test_insufficient_evidence.py        # Scenario D: Insufficient evidence & safe escalation

frontend/tests/e2e/
├── dashboard_loading.spec.ts                # E2E: Core dashboard elements & initial load
├── incident_workflow.spec.ts                # E2E: Fault simulation, war-room execution & results
├── validation_error_states.spec.ts          # E2E: Form validation & clean error banner display
└── role_dependent_access.spec.ts            # E2E: Persona switching & RBAC UI safety gate
```

### Measured Quality & Code Coverage Metrics
- **Pytest Backend Tests**: **94 passed** in **1.68 seconds** (0 failures).
- **Playwright E2E Tests**: **8 passed** in **4.20 seconds** across 5 test specs (0 failures).
- **Total Automated Tests**: **102 passed**.
- **Backend Statement Coverage**: **92%** across all packages (`api`, `core`, `agents`, `tools`, `security`).
- **Comprehensive Guide**: See [docs/testing.md](docs/testing.md) for full testing architecture and instructions.

| Module | Statements | Missing | Coverage |
|---|---|---|---|
| `core/schemas.py` | 107 | 0 | **100%** |
| `core/event_logger.py` | 57 | 0 | **100%** |
| `core/incident_board.py` | 120 | 0 | **100%** |
| `core/config.py` | 29 | 0 | **100%** |
| `api/routes/auth.py` | 25 | 0 | **100%** |
| `core/reliability.py` | 41 | 1 | **98%** |
| `agents/incident_commander.py` | 80 | 2 | **98%** |
| `security/auth.py` | 64 | 2 | **97%** |
| `agents/alert_agent.py` | 34 | 1 | **97%** |
| `agents/mitigation_agent.py` | 59 | 2 | **97%** |
| `agents/dependency_agent.py` | 47 | 2 | **96%** |
| `agents/logs_agent.py` | 45 | 2 | **96%** |
| `core/orchestrator.py` | 51 | 2 | **96%** |
| `tools/alert_tools.py` | 43 | 3 | **93%** |
| `api/routes/incidents.py` | 86 | 7 | **92%** |
| `tools/commander_tools.py` | 51 | 5 | **90%** |
| `tools/communication_tools.py` | 29 | 3 | **90%** |
| `tools/log_tools.py` | 64 | 7 | **89%** |
| `api/main.py` | 67 | 9 | **87%** |
| `core/metrics.py` | 31 | 4 | **87%** |
| `agents/communication_agent.py` | 34 | 5 | **85%** |
| `tools/mitigation_tools.py` | 79 | 16 | **80%** |
| **TOTAL** | **1393** | **114** | **92%** |

---

## 5. Security & Role-Based Access Control (RBAC)

Authentication is enforced via JWT Bearer tokens signed with `HS256`. The system implements 4 operational roles:

| Operational Persona | Username | Default Role | Permitted Actions |
|---|---|---|---|
| **Administrator** | `admin` | `Administrator` | Full administrative control, all actions. |
| **Incident Commander** | `commander` | `IncidentResponder` | Ingest alerts, trigger investigations, approve/execute mitigations. |
| **SRE / DevOps** | `sre` | `SREEngineer` | Ingest alerts, run diagnostics, manual escalation to on-call. |
| **Stakeholder** | `stakeholder` | `Stakeholder` | Read-only inspection of incidents, blackboard, and postmortems. |

### P0 Defect Resolution
A critical authentication bypass defect was identified and resolved during this audit:
- **Vulnerability**: `security/auth.py:get_current_user()` previously returned `default_operator` with `ROLE_RESPONDER` when no `Authorization` header was supplied.
- **Resolution**: Missing tokens now strictly return `401 Unauthorized` (`detail: "Authentication credentials were not provided"`). Demonstrated and verified via `tests/api/test_auth_bypass_defect.py`.

---

## 6. Execution & Verification Guide

### Running Backend Tests
Execute the entire 94-test pytest suite:
```bash
python -m pytest -v
```

Execute with coverage report:
```bash
python -m pytest --cov=api --cov=core --cov=agents --cov=tools --cov=security --cov-report=term-missing
```

Run defect verification:
```bash
python -m pytest -v tests/api/test_auth_bypass_defect.py
```

### Running Playwright E2E Browser Tests
```bash
cd frontend

# Run headlessly in parallel
npm run test:e2e

# Run with visible browser window (headed mode)
npm run test:e2e:headed

# Open interactive Playwright UI mode
npm run test:e2e:ui

# View HTML test execution report
npm run test:e2e:report
```

For full details on E2E scenarios, fixtures, and CI configuration, see [docs/testing.md](docs/testing.md).

### Running Backend API & Frontend Locally
1. Start FastAPI Backend:
   ```bash
   uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   - Swagger Documentation: `http://localhost:8000/docs`
   - Prometheus Metrics: `http://localhost:8000/metrics`

2. Start React Operations Dashboard:
   ```bash
   cd frontend
   npm run dev      # Opens at http://localhost:3000
   ```
