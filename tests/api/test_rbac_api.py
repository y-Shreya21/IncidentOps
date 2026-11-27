"""
API Tests for Role-Based Access Control (RBAC) Enforcement (Layer 6).
Tests access across all 4 operational roles:
- Administrator (Full control)
- IncidentResponder (Operational mitigation approval & investigation)
- SREEngineer (Diagnostics and escalation)
- Stakeholder (Read-only visibility)
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from security.auth import (
    ROLE_ADMIN,
    ROLE_RESPONDER,
    ROLE_SRE,
    ROLE_STAKEHOLDER,
)


@pytest.fixture
def existing_incident_id(client: TestClient, admin_token: str) -> str:
    """Helper fixture to create an initial incident for testing."""
    payload = {
        "service": "payment-api",
        "symptom": "Database latency spike",
        "severity": "critical",
        "description": "Checkout database connection timeout."
    }
    res = client.post(
        "/api/v1/incidents",
        json=payload,
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 201
    return res.json()["incident_id"]


def test_rbac_approve_mitigation_allowed_roles(
    client: TestClient,
    existing_incident_id: str,
    admin_token: str,
    responder_token: str,
):
    """
    Administrator and IncidentResponder MUST have permission to approve mitigations.
    """
    approve_body = {
        "action": "restart",
        "target_service": "postgres",
        "notes": "Admin approval test"
    }

    # 1. Administrator can approve
    res_admin = client.post(
        f"/api/v1/incidents/{existing_incident_id}/approve",
        json=approve_body,
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res_admin.status_code == 200
    assert res_admin.json()["status"] == "approved"

    # 2. IncidentResponder can approve
    approve_body["notes"] = "Responder approval test"
    res_resp = client.post(
        f"/api/v1/incidents/{existing_incident_id}/approve",
        json=approve_body,
        headers={"Authorization": f"Bearer {responder_token}"}
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["status"] == "approved"


def test_rbac_approve_mitigation_forbidden_roles(
    client: TestClient,
    existing_incident_id: str,
    sre_token: str,
    stakeholder_token: str,
):
    """
    SREEngineer and Stakeholder MUST be forbidden (403) from approving mitigations.
    Only authorized incident commanders and administrators hold mitigation authorization.
    """
    approve_body = {
        "action": "restart",
        "target_service": "postgres",
        "notes": "Attempted unauthorized mitigation"
    }

    # 1. SREEngineer -> 403 Forbidden
    res_sre = client.post(
        f"/api/v1/incidents/{existing_incident_id}/approve",
        json=approve_body,
        headers={"Authorization": f"Bearer {sre_token}"}
    )
    assert res_sre.status_code == 403
    assert "Access denied" in res_sre.json()["detail"]
    assert "SREEngineer" in res_sre.json()["detail"]

    # 2. Stakeholder -> 403 Forbidden
    res_stakeholder = client.post(
        f"/api/v1/incidents/{existing_incident_id}/approve",
        json=approve_body,
        headers={"Authorization": f"Bearer {stakeholder_token}"}
    )
    assert res_stakeholder.status_code == 403
    assert "Access denied" in res_stakeholder.json()["detail"]
    assert "Stakeholder" in res_stakeholder.json()["detail"]


def test_rbac_escalate_incident_permissions(
    client: TestClient,
    existing_incident_id: str,
    sre_token: str,
    stakeholder_token: str,
):
    """
    SREEngineers CAN escalate incidents, while read-only Stakeholders are forbidden (403).
    """
    escalate_body = {"notes": "SRE escalates to on-call."}

    # SREEngineer -> 200 Allowed
    res_sre = client.post(
        f"/api/v1/incidents/{existing_incident_id}/escalate",
        json=escalate_body,
        headers={"Authorization": f"Bearer {sre_token}"}
    )
    assert res_sre.status_code == 200
    assert res_sre.json()["status"] == "escalated"

    # Stakeholder -> 403 Forbidden
    res_stakeholder = client.post(
        f"/api/v1/incidents/{existing_incident_id}/escalate",
        json={"notes": "Stakeholder attempt"},
        headers={"Authorization": f"Bearer {stakeholder_token}"}
    )
    assert res_stakeholder.status_code == 403
    assert "Access denied" in res_stakeholder.json()["detail"]


def test_rbac_create_incident_permissions(
    client: TestClient,
    sre_token: str,
    stakeholder_token: str,
):
    """
    Stakeholder cannot create incidents, while SRE can.
    """
    payload = {
        "service": "auth-service",
        "symptom": "Token issuance latency",
        "severity": "medium",
        "description": "Auth latency test"
    }

    # Stakeholder -> 403
    res_sh = client.post(
        "/api/v1/incidents",
        json=payload,
        headers={"Authorization": f"Bearer {stakeholder_token}"}
    )
    assert res_sh.status_code == 403

    # SRE -> 201
    res_sre = client.post(
        "/api/v1/incidents",
        json=payload,
        headers={"Authorization": f"Bearer {sre_token}"}
    )
    assert res_sre.status_code == 201
