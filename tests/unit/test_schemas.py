"""
Unit Tests for Pydantic Domain Schemas and Validation Invariants (Layer 2 & Layer 8).
Validates model initialization, default factories, enum invariants,
confidence range constraints [0.0, 1.0], and JSON serialization.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from core.schemas import (
    AlertPayload,
    CommanderDecision,
    EvidenceItem,
    IncidentSeverity,
    IncidentState,
    IncidentStatus,
    MitigationProposal,
    PostmortemReport,
    StatusUpdate,
    TimelineEvent,
)


def test_severity_and_status_enums():
    """Verify string enum mappings and values."""
    assert IncidentSeverity.CRITICAL.value == "critical"
    assert IncidentSeverity.HIGH.value == "high"
    assert IncidentSeverity.MEDIUM.value == "medium"
    assert IncidentSeverity.LOW.value == "low"

    assert IncidentStatus.INVESTIGATING.value == "investigating"
    assert IncidentStatus.MITIGATING.value == "mitigating"
    assert IncidentStatus.MITIGATED.value == "mitigated"
    assert IncidentStatus.RESOLVED.value == "resolved"
    assert IncidentStatus.ESCALATED.value == "escalated"


def test_alert_payload_defaults_and_validation():
    """Verify AlertPayload automatically creates ISO timestamp and validates fields."""
    alert = AlertPayload(
        service="payment-api",
        symptom="DB connection pool timeout",
        severity=IncidentSeverity.CRITICAL,
    )
    assert alert.service == "payment-api"
    assert alert.symptom == "DB connection pool timeout"
    assert alert.severity == IncidentSeverity.CRITICAL
    assert alert.timestamp is not None
    assert len(alert.timestamp) > 10

    # Missing required service
    with pytest.raises(ValidationError):
        AlertPayload(symptom="timeout")


def test_evidence_item_defaults():
    """Verify EvidenceItem default factories."""
    item = EvidenceItem(
        evidence_id="LOG-001",
        agent="Logs Agent",
        finding="Connection refused",
        service="payment-api",
        evidence_source="logs/payment.log",
        evidence_timestamp="2026-11-02T10:00:00Z",
    )
    assert item.raw_data == {}
    assert item.evidence_id == "LOG-001"


def test_mitigation_proposal_defaults():
    """Verify MitigationProposal risk level and evidence defaults."""
    prop = MitigationProposal(
        proposal_id="PROP-001",
        agent="Mitigation Agent",
        proposed_action="restart",
        target_service="postgres",
        reason="Process stuck in deadlock",
    )
    assert prop.risk_level == "low"
    assert prop.supporting_evidence == []


def test_commander_decision_confidence_range():
    """Verify confidence value must satisfy 0.0 <= confidence <= 1.0."""
    valid_dec = CommanderDecision(
        incident_id="INC-001",
        likely_root_cause="Database crash",
        mitigation_decision="restart",
        target_service="postgres",
        decision_reason="Confirmed in logs",
        decision_status="recommended",
        incident_status=IncidentStatus.MITIGATING,
        confidence=0.95,
    )
    assert valid_dec.confidence == 0.95

    # Negative confidence
    with pytest.raises(ValidationError):
        CommanderDecision(
            incident_id="INC-001",
            likely_root_cause="Database crash",
            mitigation_decision="restart",
            target_service="postgres",
            decision_reason="Confirmed",
            decision_status="recommended",
            incident_status=IncidentStatus.MITIGATING,
            confidence=-0.05,
        )

    # Exceeding 1.0
    with pytest.raises(ValidationError):
        CommanderDecision(
            incident_id="INC-001",
            likely_root_cause="Database crash",
            mitigation_decision="restart",
            target_service="postgres",
            decision_reason="Confirmed",
            decision_status="recommended",
            incident_status=IncidentStatus.MITIGATING,
            confidence=1.05,
        )


def test_timeline_event_defaults():
    """Verify TimelineEvent payload and evidence list defaults."""
    evt = TimelineEvent(
        event_id="EVT-00001",
        incident_id="INC-001",
        agent="Alert Agent",
        event_type="incident_created",
        timestamp="2026-11-02T10:00:00Z",
    )
    assert evt.payload == {}
    assert evt.evidence_ids == []


def test_incident_state_initial_defaults():
    """Verify IncidentState starts in INVESTIGATING status with empty collections."""
    state = IncidentState(
        incident_id="INC-100",
        service="checkout",
        symptom="Crash",
        severity=IncidentSeverity.HIGH,
        created_at="2026-11-02T10:00:00Z",
        description="Checkout crash",
    )
    assert state.status == IncidentStatus.INVESTIGATING
    assert state.evidence == []
    assert state.mitigation_proposals == []
    assert state.decision is None
    assert state.status_updates == []
    assert state.timeline == []
    assert state.escalation_status == "none"


def test_postmortem_serialization():
    """Verify PostmortemReport model serialization round-trip."""
    pm = PostmortemReport(
        incident_id="INC-200",
        affected_service="payment-api",
        severity=IncidentSeverity.CRITICAL,
        incident_description="Test incident",
        likely_root_cause="PostgreSQL deadlocks",
        commander_decision="restart",
        decision_justification="Authorized by operator",
        escalation_status="none",
        final_incident_status=IncidentStatus.RESOLVED,
        generated_at="2026-11-02T11:00:00Z",
    )
    data = pm.model_dump()
    assert data["incident_id"] == "INC-200"
    assert data["final_incident_status"] == "resolved"
    reconstructed = PostmortemReport(**data)
    assert reconstructed.incident_id == pm.incident_id
