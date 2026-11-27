"""
API Tests for Prometheus Observability Metrics Endpoint (Layer 4 & Layer 9).
Validates Prometheus text formatting, metric definitions, and guarantees
that scraping metrics does not trigger side effects or incident creation.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_metrics_endpoint_availability(client: TestClient):
    """Verify /metrics returns HTTP 200 and Prometheus text/plain content type."""
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "text/plain" in res.headers.get("content-type", "")


def test_metrics_content_structure(client: TestClient):
    """Verify expected Prometheus HELP, TYPE, and counter/gauge lines exist."""
    res = client.get("/metrics")
    assert res.status_code == 200
    body = res.text

    # Check for core metric definitions
    assert "# HELP incidentops_uptime_seconds" in body
    assert "# TYPE incidentops_uptime_seconds gauge" in body
    assert "# HELP incidentops_investigations_total" in body
    assert "# TYPE incidentops_investigations_total counter" in body
    assert "# HELP incidentops_incidents_by_severity" in body
    assert "# TYPE incidentops_incidents_by_severity counter" in body


def test_metrics_idempotency_no_side_effects(client: TestClient, responder_token: str):
    """Verify that polling /metrics does not create incidents or mutate state."""
    headers = {"Authorization": f"Bearer {responder_token}"}
    
    # Check baseline incidents
    initial_res = client.get("/api/v1/incidents", headers=headers)
    initial_count = len(initial_res.json())

    # Scrape metrics multiple times
    for _ in range(5):
        res = client.get("/metrics")
        assert res.status_code == 200

    # Ensure incident count remains unchanged
    after_res = client.get("/api/v1/incidents", headers=headers)
    after_count = len(after_res.json())
    assert after_count == initial_count
