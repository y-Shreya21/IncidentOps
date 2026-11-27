# Testing Guide: AI IncidentOps

This document provides a guide to the testing architecture of **AI IncidentOps**, covering the backend Pytest test suite, the Playwright end-to-end (E2E) browser automation suite for the React dashboard, and continuous integration via GitHub Actions.

---

## 1. Testing Architecture Overview

```
                      ┌────────────────────────────────────────┐
                      │        End-to-End Browser Tests        │
                      │       (Playwright + TypeScript)        │
                      │   5 Specs • 8 Tests • Real Browser     │
                      └──────────────────┬─────────────────────┘
                                         │
                      ┌──────────────────┴─────────────────────┐
                      │             API Test Suite             │
                      │          (FastAPI TestClient)          │
                      │     Auth, RBAC, Ingestion, Safety      │
                      └──────────────────┬─────────────────────┘
                                         │
                      ┌──────────────────┴─────────────────────┐
                      │            Unit Test Suite             │
                      │       (Pytest • Isolated DB)           │
                      │  Tools, Blackboard, Schemas, Cache     │
                      └────────────────────────────────────────┘
```

The testing strategy validates system safety invariants, role-based access control (RBAC), multi-agent investigation workflows, and front-to-back user experience across all layers.

---

## 2. Playwright E2E Browser Testing

The dashboard is tested using **Playwright** with **TypeScript** inside `frontend/tests/e2e/`. Tests run against the Vite development server on `http://127.0.0.1:3000` with automated proxying to the FastAPI backend.

### 2.1 Installation

To set up Playwright and download required browser binaries:

```bash
# Navigate to the frontend directory
cd frontend

# Install npm dependencies (includes @playwright/test)
npm install

# Download Chromium browser and OS dependencies
npx playwright install --with-deps chromium
```

---

### 2.2 Running E2E Tests Locally

#### Headless Mode (Default)
Runs all E2E specs headlessly in parallel:
```bash
cd frontend
npm run test:e2e
```

#### Headed Mode (Visible Browser Window)
Watch the browser interact with the dashboard in real-time:
```bash
cd frontend
npm run test:e2e:headed
```

#### Interactive UI Mode
Opens Playwright's interactive test runner with time-travel debugging:
```bash
cd frontend
npm run test:e2e:ui
```

#### Running a Single Test File
```bash
cd frontend
npx playwright test tests/e2e/1_dashboard_rendering.spec.ts
```

---

### 2.3 Viewing Playwright HTML Reports & Artifacts

Playwright automatically generates an HTML report and saves failure artifacts (traces, screenshots, videos):

```bash
cd frontend
npm run test:e2e:report
```

#### Artifact Locations
- **HTML Report**: `frontend/playwright-report/index.html`
- **Failure Traces & Screenshots**: `frontend/test-results/`
- **Trace Viewer**: If a test fails, inspect the complete DOM and network timeline:
  ```bash
  npx playwright show-trace frontend/test-results/<test-folder>/trace.zip
  ```

---

## 3. Covered User Workflows & E2E Scenarios

| Spec File | Scenario | Verified Behaviors |
|---|---|---|
| [`1_dashboard_rendering.spec.ts`](file:///Users/shreyayadav/IncidentOps/frontend/tests/e2e/1_dashboard_rendering.spec.ts) | **Dashboard Rendering** | Header branding, 8 primary navigation tabs, default `IncidentResponder` persona badge, 4 KPI metrics cards, monitored service topology cards, and simulator triggers. |
| [`2_incident_list.spec.ts`](file:///Users/shreyayadav/IncidentOps/frontend/tests/e2e/2_incident_list.spec.ts) | **Incident List & Empty States** | Overview empty state message, Registry empty state message, multi-incident table rendering with severity badges, reactive keyword search, and severity dropdown filtering. |
| [`3_incident_interaction.spec.ts`](file:///Users/shreyayadav/IncidentOps/frontend/tests/e2e/3_incident_interaction.spec.ts) | **Incident Interaction** | Selecting an incident from the table or Navbar, opening the Agent War-Room, inspecting findings from Alert, Logs, Dependency, Mitigation, and Commander agents, and reviewing human-in-the-loop safety gates. |
| [`4_role_permissions.spec.ts`](file:///Users/shreyayadav/IncidentOps/frontend/tests/e2e/4_role_permissions.spec.ts) | **Authentication & RBAC** | Default persona authorization, switching to `Stakeholder` in Settings, verifying navbar badge updates, enforcing HTTP 403 safety gate rejection on unauthorized mitigation approval, and error banner dismissal. |
| [`5_validation_error_states.spec.ts`](file:///Users/shreyayadav/IncidentOps/frontend/tests/e2e/5_validation_error_states.spec.ts) | **Validation & Error UX** | Ingesting invalid alert payloads, asserting clear and human-readable error messages, preventing raw `[object Object]` error leaks, and error banner dismissal. |

---

## 4. Backend Pytest Suite

The backend test suite validates all API routes, agents, tools, Blackboard state, and security invariants using an isolated SQLite database in `tmp_path`.

### Running Backend Tests with Code Coverage
```bash
# In the repository root
pytest --cov=api --cov=core --cov=agents --cov=tools --cov=security --cov-report=term-missing
```

- **Current Suite**: 94 tests
- **Coverage**: 92% statement coverage across 1,393 statements

---

## 5. CI/CD Pipeline (GitHub Actions)

The workflow defined in [`.github/workflows/ci.yml`](file:///Users/shreyayadav/IncidentOps/.github/workflows/ci.yml) executes on every push and pull request:

1. **`backend-test`**:
   - Python 3.11 environment.
   - Runs `pytest` with `pytest-cov`, generating `coverage.xml`.
   - Uploads backend coverage artifact.
2. **`frontend-build`**:
   - Node.js 20 environment.
   - Runs `tsc && vite build` to verify type safety and bundle creation.
3. **`frontend-e2e`**:
   - Sets up Python 3.11 and installs backend requirements.
   - Launches the FastAPI backend service in the background (`uvicorn api.main:app`) and waits for `/api/v1/health` readiness.
   - Installs Playwright Chromium with system dependencies (`npx playwright install --with-deps chromium`).
   - Runs `npm run test:e2e` in parallel.
   - Uploads `playwright-report/` and failure traces (`test-results/`) on every run via `actions/upload-artifact@v4`.
4. **`docker-build`**:
   - Validates `docker compose config` for production deployment consistency.
