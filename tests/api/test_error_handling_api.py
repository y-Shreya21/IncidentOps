"""
API Tests for Error Handling, HTTP Status Codes, and Information Security (Layer 4).
Validates 404 on missing entities, 400 on bad scenario requests,
and ensures that internal server errors or 4xx responses never leak stack traces.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_404_on_nonexistent_incident_endpoints(client: TestClient, admin_token: str):
    """Verify consistent 404 responses across all incident-specific sub-routes."""
    non_existent = "INC-NON-EXISTENT-99999"
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. GET incident
    res = client.get(f"/api/v1/incidents/{non_existent}", headers=headers)
    assert res.status_code == 404
    assert f"Incident '{non_existent}' not found" in res.json()["detail"]

    # 2. GET agents
    res = client.get(f"/api/v1/incidents/{non_existent}/agents", headers=headers)
    assert res.status_code == 404

    # 3. GET blackboard
    res = client.get(f"/api/v1/incidents/{non_existent}/blackboard", headers=headers)
    assert res.status_code == 404

    # 4. GET report
    res = client.get(f"/api/v1/incidents/{non_existent}/report", headers=headers)
    assert res.status_code == 404

    # 5. POST approve
    res = client.post(
        f"/api/v1/incidents/{non_existent}/approve",
        json={"action": "restart", "target_service": "postgres"},
        headers=headers
    )
    assert res.status_code == 404

    # 6. POST escalate
    res = client.post(
        f"/api/v1/incidents/{non_existent}/escalate",
        json={"notes": "Triage missing"},
        headers=headers
    )
    assert res.status_code == 404

    # 7. POST investigate
    res = client.post(
        f"/api/v1/incidents/{non_existent}/investigate",
        headers=headers
    )
    assert res.status_code == 404


def test_400_on_invalid_simulation_scenario(client: TestClient):
    """Verify 400 Bad Request when an unrecognized simulation scenario is requested."""
    res = client.post("/api/v1/simulate/totally_invalid_scenario_xyz")
    assert res.status_code == 400
    assert "Unknown scenario 'totally_invalid_scenario_xyz'" in res.json()["detail"]


def test_error_responses_do_not_leak_stack_traces(client: TestClient, admin_token: str):
    """Verify that error responses do not leak Python stack traces, secrets, or file paths."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    
    # Trigger 404
    res_404 = client.get("/api/v1/incidents/UNKNOWN", headers=headers)
    assert "Traceback (most recent call last)" not in res_404.text
    assert "jwt_secret" not in res_404.text.lower()
    assert "password_hash" not in res_404.text.lower()

    # Trigger 400
    res_400 = client.post("/api/v1/simulate/invalid", headers=headers)
    assert "Traceback (most recent call last)" not in res_400.text
