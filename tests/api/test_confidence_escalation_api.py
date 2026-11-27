"""
API and Tool Tests for Confidence Score Calculation and Escalation Boundary Rules.
Validates:
- Threshold boundary (< 0.35, == 0.35, > 0.35)
- Safety invariant: confidence <= 0.35 triggers 'hold_and_escalate' and sets 'escalation_required' = True
- Confidence > 0.35 allows mitigation recommendations to proceed
- Boundary edge cases: 0.0, 1.0, negative values, values > 1.0, and non-numeric inputs
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient

from core.schemas import CommanderDecision, IncidentStatus
from tools.commander_tools import CommanderTools


def test_confidence_strictly_below_threshold():
    """
    Confidence < 0.35 (e.g., 0.20) MUST enforce hold_and_escalate,
    escalation_required=True, and ESCALATED incident status.
    """
    tools = CommanderTools()
    decision_payload = {
        "incident_id": "INC-TEST-CONF-01",
        "likely_root_cause": "Ambiguous symptoms across multiple tiers",
        "root_cause_evidence": [],
        "mitigation_decision": "restart",  # Attempted mitigation
        "target_service": "payment-api",
        "decision_reason": "Low signal correlation in telemetry",
        "confidence": 0.20,
    }

    res = tools.record_incident_decision(decision_payload)
    assert res["success"] is True
    dec = res["decision"]
    assert dec["confidence"] == 0.20
    assert dec["mitigation_decision"] == "hold_and_escalate"
    assert dec["decision_status"] == "insufficient_evidence"
    assert dec["escalation_required"] is True
    assert dec["incident_status"] == "escalated"


def test_confidence_exact_boundary():
    """
    Confidence == 0.35 (exact boundary) MUST enforce hold_and_escalate
    and trigger escalation.
    """
    tools = CommanderTools()
    decision_payload = {
        "incident_id": "INC-TEST-CONF-02",
        "likely_root_cause": "Insufficient telemetry evidence",
        "mitigation_decision": "rollback",
        "target_service": "auth-service",
        "decision_reason": "Confidence right at threshold",
        "confidence": 0.35,
    }

    res = tools.record_incident_decision(decision_payload)
    assert res["success"] is True
    dec = res["decision"]
    assert dec["confidence"] == 0.35
    assert dec["mitigation_decision"] == "hold_and_escalate"
    assert dec["escalation_required"] is True
    assert dec["incident_status"] == "escalated"


def test_confidence_above_threshold():
    """
    Confidence > 0.35 (e.g., 0.88 or 0.36) allows mitigation recommendation
    to proceed without forced escalation.
    """
    tools = CommanderTools()
    decision_payload = {
        "incident_id": "INC-TEST-CONF-03",
        "likely_root_cause": "High CPU saturation",
        "mitigation_decision": "restart",
        "target_service": "payment-api",
        "decision_reason": "High confidence correlation in worker logs",
        "confidence": 0.88,
    }

    res = tools.record_incident_decision(decision_payload)
    assert res["success"] is True
    dec = res["decision"]
    assert dec["confidence"] == 0.88
    assert dec["mitigation_decision"] == "restart"
    assert dec["decision_status"] == "recommended"
    assert dec["escalation_required"] is False
    assert dec["incident_status"] == "mitigating"


def test_confidence_edge_cases_zero_and_one():
    """
    Validates extreme boundaries: 0.0 and 1.0.
    """
    tools = CommanderTools()
    
    # 0.0 -> Must escalate
    res_zero = tools.record_incident_decision({
        "incident_id": "INC-ZERO",
        "likely_root_cause": "No data",
        "mitigation_decision": "restart",
        "decision_reason": "Zero confidence",
        "confidence": 0.0,
    })
    assert res_zero["success"] is True
    assert res_zero["decision"]["confidence"] == 0.0
    assert res_zero["decision"]["mitigation_decision"] == "hold_and_escalate"
    assert res_zero["decision"]["escalation_required"] is True

    # 1.0 -> Perfect certainty
    res_one = tools.record_incident_decision({
        "incident_id": "INC-ONE",
        "likely_root_cause": "Definitive crash",
        "mitigation_decision": "restart",
        "decision_reason": "Absolute evidence match",
        "confidence": 1.0,
    })
    assert res_one["success"] is True
    assert res_one["decision"]["confidence"] == 1.0
    assert res_one["decision"]["mitigation_decision"] == "restart"
    assert res_one["decision"]["escalation_required"] is False


def test_confidence_non_numeric_handling():
    """
    Non-numeric confidence inputs (e.g., string 'high' or None) must safely
    default to 0.35 (conservative escalation) without crashing.
    """
    tools = CommanderTools()
    res = tools.record_incident_decision({
        "incident_id": "INC-NON-NUMERIC",
        "likely_root_cause": "Unknown parse",
        "mitigation_decision": "restart",
        "decision_reason": "String passed instead of float",
        "confidence": "not-a-number",
    })
    assert res["success"] is True
    assert res["decision"]["confidence"] == 0.35
    assert res["decision"]["escalation_required"] is True


def test_commander_decision_schema_range_validation():
    """
    Validates Pydantic schema rejection of out-of-range confidence values.
    """
    base_kwargs = {
        "incident_id": "INC-VAL",
        "likely_root_cause": "Test",
        "mitigation_decision": "restart",
        "target_service": "test-svc",
        "decision_reason": "Test reason",
        "decision_status": "recommended",
        "incident_status": IncidentStatus.MITIGATING,
    }

    # Negative confidence (< 0.0) -> ValidationError
    with pytest.raises(ValidationError):
        CommanderDecision(**base_kwargs, confidence=-0.1)

    # Exceeding confidence (> 1.0) -> ValidationError
    with pytest.raises(ValidationError):
        CommanderDecision(**base_kwargs, confidence=1.5)


def test_simulation_insufficient_evidence_api(client: TestClient, responder_token: str):
    """
    Validates that the /api/v1/simulate/insufficient_evidence endpoint triggers
    confidence <= 0.35, sets hold_and_escalate, and marks escalation_required.
    """
    res = client.post(
        "/api/v1/simulate/insufficient_evidence?auto_respond=true",
        headers={"Authorization": f"Bearer {responder_token}"}
    )
    assert res.status_code == 200
    data = res.json()
    postmortem = data["postmortem"]
    assert postmortem["mitigation_recommendation"] == "hold_and_escalate"
    assert postmortem["escalation_status"] == "escalated"
