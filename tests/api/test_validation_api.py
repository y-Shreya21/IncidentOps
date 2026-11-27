"""
API Tests for Request Validation and Boundary Conditions (Layer 2 & Layer 4).
Tests Pydantic validation on incoming requests, missing mandatory fields,
invalid enum values, malformed JSON, and string length boundaries.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_alert_missing_service_field(client: TestClient, admin_token: str):
    """Verify 422 Unprocessable Entity when 'service' field is absent."""
    payload = {
        "symptom": "Database latency spike",
        "severity": "critical",
        "description": "Missing service attribute"
    }
    res = client.post(
        "/api/v1/incidents/alert",
        json=payload,
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 422
    errors = res.json()["detail"]
    assert any("service" in str(e["loc"]) for e in errors)


def test_alert_missing_symptom_field(client: TestClient, admin_token: str):
    """Verify 422 Unprocessable Entity when 'symptom' field is absent."""
    payload = {
        "service": "payment-api",
        "severity": "critical",
        "description": "Missing symptom attribute"
    }
    res = client.post(
        "/api/v1/incidents/alert",
        json=payload,
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 422
    errors = res.json()["detail"]
    assert any("symptom" in str(e["loc"]) for e in errors)


def test_alert_invalid_severity_enum(client: TestClient, admin_token: str):
    """Verify 422 Unprocessable Entity when 'severity' is not a valid IncidentSeverity enum."""
    payload = {
        "service": "payment-api",
        "symptom": "High latency",
        "severity": "catastrophic_emergency",  # Invalid enum value
        "description": "Test invalid severity"
    }
    res = client.post(
        "/api/v1/incidents/alert",
        json=payload,
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 422
    errors = res.json()["detail"]
    assert any("severity" in str(e["loc"]) for e in errors)


def test_alert_empty_body(client: TestClient, admin_token: str):
    """Verify 422 Unprocessable Entity on empty JSON object."""
    res = client.post(
        "/api/v1/incidents/alert",
        json={},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 422


def test_alert_malformed_json_syntax(client: TestClient, admin_token: str):
    """Verify 422 when request body contains invalid JSON syntax."""
    res = client.post(
        "/api/v1/incidents/alert",
        content="{\"service\": \"payment-api\", unclosed_json...",
        headers={
            "Authorization": f"Bearer {admin_token}",
            "Content-Type": "application/json"
        }
    )
    assert res.status_code == 422


def test_alert_wrong_data_types(client: TestClient, admin_token: str):
    """Verify 422 when field types do not match Pydantic schema expectations."""
    payload = {
        "service": ["payment-api", "unexpected-list"],  # Should be string
        "symptom": {"nested": "not_a_string"},          # Should be string
        "severity": "critical"
    }
    res = client.post(
        "/api/v1/incidents/alert",
        json=payload,
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 422


def test_approve_mitigation_missing_fields(client: TestClient, responder_token: str):
    """Verify 422 when approving mitigation without required action or target_service."""
    res = client.post(
        "/api/v1/incidents/INC-9999/approve",
        json={"notes": "Missing action and target_service"},
        headers={"Authorization": f"Bearer {responder_token}"}
    )
    assert res.status_code == 422
    errors = res.json()["detail"]
    locs = [str(e["loc"]) for e in errors]
    assert any("action" in l for l in locs)
    assert any("target_service" in l for l in locs)
