"""
Unit Tests for Append-Only Event Logger (Layer 6 & Layer 7).
Validates monotonic ID sequence generation, JSON serialization integrity,
chronological retrieval order, and cross-incident event isolation.
"""

from __future__ import annotations

from pathlib import Path
import pytest

from core.event_logger import EventLogger


def test_event_logger_monotonic_id_generation(tmp_path: Path):
    """Verify that event IDs increment monotonically per incident."""
    db_file = tmp_path / "events_test.db"
    logger = EventLogger(db_file)
    incident_id = "INC-1234"

    e1 = logger.log_event(incident_id, "Alert Agent", "incident_created", {"severity": "critical"})
    e2 = logger.log_event(incident_id, "Logs Agent", "evidence_posted", {"finding": "Crash"})
    e3 = logger.log_event(incident_id, "Incident Commander", "decision_recorded", {"action": "restart"})

    assert e1.event_id == "EVT-1234-001"
    assert e2.event_id == "EVT-1234-002"
    assert e3.event_id == "EVT-1234-003"


def test_event_logger_chronological_ordering(tmp_path: Path):
    """Verify that retrieved events strictly follow append sequence."""
    db_file = tmp_path / "order_test.db"
    logger = EventLogger(db_file)
    incident_id = "INC-9999"

    for i in range(10):
        logger.log_event(
            incident_id=incident_id,
            agent=f"Agent-{i}",
            event_type="test_step",
            payload={"step_index": i}
        )

    events = logger.get_events(incident_id)
    assert len(events) == 10
    for idx, evt in enumerate(events):
        assert evt.payload["step_index"] == idx
        assert evt.agent == f"Agent-{idx}"


def test_event_logger_payload_serialization(tmp_path: Path):
    """Verify complex nested payloads and evidence IDs round-trip safely."""
    db_file = tmp_path / "payload_test.db"
    logger = EventLogger(db_file)
    incident_id = "INC-PAYLOAD"

    nested_payload = {
        "metadata": {"cluster": "us-east-1", "retries": 3},
        "flags": [True, False, True],
        "metrics": {"p99_latency_ms": 142.5}
    }
    evidence_ids = ["EVID-001", "EVID-002", "EVID-003"]

    logged = logger.log_event(
        incident_id=incident_id,
        agent="Dependency Agent",
        event_type="health_probed",
        payload=nested_payload,
        evidence_ids=evidence_ids
    )

    reloaded_events = logger.get_events(incident_id)
    assert len(reloaded_events) == 1
    reloaded = reloaded_events[0]
    assert reloaded.payload == nested_payload
    assert reloaded.evidence_ids == evidence_ids


def test_event_logger_multi_incident_isolation(tmp_path: Path):
    """Verify events logged for one incident do not leak into another incident's query."""
    db_file = tmp_path / "isolation_test.db"
    logger = EventLogger(db_file)

    logger.log_event("INC-AAA", "Agent A", "step_a")
    logger.log_event("INC-BBB", "Agent B", "step_b")
    logger.log_event("INC-AAA", "Agent A", "step_a2")

    events_a = logger.get_events("INC-AAA")
    events_b = logger.get_events("INC-BBB")

    assert len(events_a) == 2
    assert all(e.incident_id == "INC-AAA" for e in events_a)

    assert len(events_b) == 1
    assert events_b[0].incident_id == "INC-BBB"

    all_events = logger.get_all_events()
    assert len(all_events) == 3
