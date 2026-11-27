"""
Phase 4 Defect Demonstration Test: P0 Authentication Bypass Vulnerability.
Vulnerability:
In security/auth.py, get_current_user() silently falls back to:
UserAuth(username="default_operator", role=ROLE_RESPONDER, email="operator@incidentops.internal")
when no token is provided.

Impact:
Unauthenticated HTTP requests without any Authorization header are granted
IncidentResponder authority and can approve mitigations or escalate incidents.

Expected Behavior:
Any unauthenticated request to protected endpoints MUST be rejected with HTTP 401 Unauthorized.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_unauthenticated_request_to_protected_me_endpoint_rejected(client: TestClient):
    """
    CRITICAL DEFECT CHECK:
    An unauthenticated GET /api/v1/auth/me (no Authorization header)
    MUST return HTTP 401 Unauthorized, NOT 200 with default_operator.
    """
    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401, (
        f"Security vulnerability detected! Expected 401 Unauthorized, "
        f"but received {res.status_code} with body: {res.text}. "
        f"Unauthenticated request was granted default_operator access!"
    )


def test_unauthenticated_request_to_approve_mitigation_rejected(
    client: TestClient,
    admin_token: str,
):
    """
    CRITICAL DEFECT CHECK:
    An unauthenticated POST /api/v1/incidents/{id}/approve
    MUST return HTTP 401 Unauthorized.
    """
    # 1. Create an incident with valid admin token
    payload = {
        "service": "payment-api",
        "symptom": "DB timeout",
        "severity": "critical",
        "description": "Auth bypass test incident"
    }
    create_res = client.post(
        "/api/v1/incidents",
        json=payload,
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert create_res.status_code == 201
    incident_id = create_res.json()["incident_id"]

    # 2. Attempt to approve mitigation WITHOUT ANY Authorization header
    unauth_approve_res = client.post(
        f"/api/v1/incidents/{incident_id}/approve",
        json={"action": "restart", "target_service": "postgres"}
        # NO headers passed
    )

    assert unauth_approve_res.status_code == 401, (
        f"Security vulnerability detected! Unauthenticated caller was allowed "
        f"to execute mitigation approval! Status: {unauth_approve_res.status_code}, "
        f"body: {unauth_approve_res.text}"
    )
