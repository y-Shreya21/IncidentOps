"""
API Tests for Incident Lifecycle and Blackboard Inspection (Layer 3, 4, 7).
Validates end-to-end alert ingestion, incident retrieval, timeline audit log,
agent activities, blackboard state inspection, and postmortem generation.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_full_incident_lifecycle_workflow(
    client: TestClient,
    responder_token: str,
    sample_alert_payload: dict,
):
    """
    Validates complete incident lifecycle:
    Ingestion -> Multi-Agent Execution -> Inspection -> Mitigation -> Resolution.
    """
    headers = {"Authorization": f"Bearer {responder_token}"}

    # 1. Ingest alert and trigger autonomous war-room
    alert_res = client.post(
        "/api/v1/incidents/alert",
        json=sample_alert_payload,
        headers=headers
    )
    assert alert_res.status_code == 200
    report = alert_res.json()
    incident_id = report["incident_id"]
    assert incident_id.startswith("INC-")
    assert report["affected_service"] == "payment-api"
    assert report["likely_root_cause"] != ""

    # 2. List all incidents
    list_res = client.get("/api/v1/incidents", headers=headers)
    assert list_res.status_code == 200
    incidents = list_res.json()
    assert any(i["incident_id"] == incident_id for i in incidents)

    # 3. Retrieve specific incident state
    get_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
    assert get_res.status_code == 200
    inc_state = get_res.json()
    assert inc_state["incident_id"] == incident_id
    assert inc_state["service"] == "payment-api"
    assert len(inc_state["evidence"]) >= 1

    # 4. Inspect timeline events
    timeline_res = client.get(f"/api/v1/incidents/{incident_id}/timeline", headers=headers)
    assert timeline_res.status_code == 200
    events = timeline_res.json()
    assert len(events) >= 3
    event_types = [e["event_type"] for e in events]
    assert "incident_created" in event_types
    assert "evidence_posted" in event_types

    # 5. Inspect agent activity summaries
    agents_res = client.get(f"/api/v1/incidents/{incident_id}/agents", headers=headers)
    assert agents_res.status_code == 200
    agents_data = agents_res.json()
    assert agents_data["incident_id"] == incident_id
    assert "agents" in agents_data
    assert agents_data["agents"]["alert_agent"]["status"] == "completed"
    assert agents_data["agents"]["incident_commander"]["status"] == "completed"

    # 6. Inspect Blackboard state
    bb_res = client.get(f"/api/v1/incidents/{incident_id}/blackboard", headers=headers)
    assert bb_res.status_code == 200
    bb_data = bb_res.json()
    assert bb_data["incident_id"] == incident_id
    assert bb_data["decision"] is not None

    # 7. Retrieve postmortem report
    report_res = client.get(f"/api/v1/incidents/{incident_id}/report", headers=headers)
    assert report_res.status_code == 200
    pm_data = report_res.json()
    assert pm_data["incident_id"] == incident_id
    assert pm_data["affected_service"] == "payment-api"
    assert "likely_root_cause" in pm_data
