"""
Unit Tests for all 12 Agent Tools across the 6 Specialized Agents (Layer 5).
Validates tool contracts, input normalization, edge cases, safety gates,
precondition rejection, and evidence grounding.
"""

from __future__ import annotations

from pathlib import Path
import pytest

from tools.alert_tools import AlertTools, validate_alert, lookup_service_metadata
from tools.log_tools import LogTools, retrieve_recent_logs, analyze_log_patterns
from tools.dependency_tools import DependencyTools, retrieve_service_dependencies, check_service_health
from tools.mitigation_tools import MitigationTools, retrieve_runbook, evaluate_mitigation_preconditions
from tools.commander_tools import CommanderTools, validate_evidence, record_incident_decision
from tools.communication_tools import CommunicationTools, retrieve_status_template, generate_status_update


# ==============================================================================
# Agent 1: Alert Agent Tools
# ==============================================================================

def test_alert_tool_validate_alert():
    """Verify alert normalization and validation logic."""
    tools = AlertTools()

    # Valid payload
    valid_res = tools.validate_alert({
        "service": "payment-api",
        "symptom": "500 Internal Error",
        "severity": "CRITICAL"
    })
    assert valid_res["valid"] is True
    assert valid_res["normalized_alert"]["severity"] == "critical"

    # Missing mandatory service field
    missing_svc = tools.validate_alert({"symptom": "Error", "severity": "high"})
    assert missing_svc["valid"] is False
    assert "service" in missing_svc["error"]

    # Missing symptom field
    missing_sym = tools.validate_alert({"service": "auth-service"})
    assert missing_sym["valid"] is False
    assert "symptom" in missing_sym["error"]


def test_alert_tool_lookup_service_metadata():
    """Verify service registry metadata retrieval."""
    tools = AlertTools()
    res = tools.lookup_service_metadata("payment-api")
    assert res["found"] is True
    assert res["metadata"]["tier"] == "tier-1"
    assert "postgres" in res["metadata"]["dependencies"]

    # Non-existent service
    unknown = tools.lookup_service_metadata("non-existent-ghost-service")
    assert unknown["found"] is False


# ==============================================================================
# Agent 2: Logs Agent Tools
# ==============================================================================

def test_log_tool_retrieve_recent_logs(tmp_path: Path):
    """Verify log file reading and line limit truncation."""
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    svc_log = log_dir / "checkout.log"

    lines = [f"2026-11-02 10:0{i}:00 [INFO] Request {i}\n" for i in range(15)]
    lines.append("2026-11-02 10:15:00 [ERROR] ConnectionResetError: peer reset connection\n")
    with open(svc_log, "w", encoding="utf-8") as f:
        f.writelines(lines)

    tools = LogTools(logs_dir=log_dir)
    res = tools.retrieve_recent_logs("checkout", max_lines=5)
    assert res["success"] is True
    assert len(res["log_lines"]) == 5
    assert "ConnectionResetError" in res["log_lines"][-1]

    # Non-existent service log
    missing = tools.retrieve_recent_logs("non-existent-svc")
    assert missing["success"] is False
    assert "not found" in missing["error"].lower()


def test_log_tool_analyze_log_patterns():
    """Verify error pattern matching and signature extraction."""
    tools = LogTools()

    # Database timeout pattern
    db_logs = [
        "2026-11-02 10:00:00 [ERROR] psycopg2.OperationalError: connection timeout",
        "2026-11-02 10:00:01 [ERROR] pool exhausted"
    ]
    db_analysis = tools.analyze_log_patterns(db_logs, "payment-api")
    assert db_analysis["has_errors"] is True
    assert db_analysis["primary_pattern"] == "database_connection_timeout"

    # Clean / healthy logs
    clean_logs = [
        "2026-11-02 10:00:00 [INFO] Server started",
        "2026-11-02 10:00:01 [INFO] Health probe OK"
    ]
    clean_analysis = tools.analyze_log_patterns(clean_logs, "payment-api")
    assert clean_analysis["has_errors"] is False
    assert clean_analysis["primary_pattern"] is None


# ==============================================================================
# Agent 3: Dependency Agent Tools
# ==============================================================================

def test_dependency_tool_retrieve_dependencies():
    """Verify topology dependency lookup."""
    tools = DependencyTools()
    res = tools.retrieve_service_dependencies("payment-api")
    assert res["success"] is True
    assert "postgres" in res["dependencies"]

    # Unknown service fallback
    unknown = tools.retrieve_service_dependencies("unknown-svc")
    assert unknown["success"] is False
    assert "not found" in unknown["error"].lower()
    assert unknown["dependencies"] == []


def test_dependency_tool_check_service_health():
    """Verify health check probe fallback behavior."""
    tools = DependencyTools()
    health = tools.check_service_health("payment-api")
    assert health["status"] in ("healthy", "unhealthy")
    assert "latency_ms" in health


# ==============================================================================
# Agent 4: Mitigation Agent Tools
# ==============================================================================

def test_mitigation_tool_retrieve_runbook():
    """Verify runbook pattern matching and default fallback."""
    tools = MitigationTools()
    rb = tools.retrieve_runbook("database connection timeout")
    assert rb["found"] is True
    assert rb["runbook"]["recommended_action"] == "restart"

    # Unknown pattern fallback
    unknown = tools.retrieve_runbook("completely unknown mysterious phenomenon")
    assert unknown["found"] is True
    assert unknown["runbook"]["recommended_action"] == "hold_and_escalate"


def test_mitigation_tool_preconditions_safety():
    """Verify that dangerous speculative actions are blocked by precondition checks."""
    tools = MitigationTools()

    # Speculative rollback without deployment bug signature MUST be rejected
    speculative_rollback = tools.evaluate_mitigation_preconditions(
        action="rollback",
        target_service="payment-api",
        evidence_summary={
            "has_log_errors": True,
            "primary_pattern": "database_timeout",
            "recent_deployment": False
        }
    )
    assert speculative_rollback["preconditions_met"] is False
    assert speculative_rollback["risk_level"] == "high"

    # Justified rollback with confirmed deployment bug MUST be accepted
    justified_rollback = tools.evaluate_mitigation_preconditions(
        action="rollback",
        target_service="payment-api",
        evidence_summary={
            "has_log_errors": True,
            "primary_pattern": "deployment_bug_crash",
            "recent_deployment": True
        }
    )
    assert justified_rollback["preconditions_met"] is True


# ==============================================================================
# Agent 5: Incident Commander Tools
# ==============================================================================

def test_commander_tool_validate_evidence():
    """Verify evidence grounding and rejection of unposted / hallucinated IDs."""
    tools = CommanderTools()
    blackboard_evidence = [
        {"evidence_id": "LOG-001", "agent": "Logs Agent", "finding": "DB Timeout", "evidence_source": "log"}
    ]

    # Valid citation
    valid_res = tools.validate_evidence(["LOG-001"], blackboard_evidence)
    assert valid_res["all_valid"] is True
    assert valid_res["valid_count"] == 1
    assert valid_res["missing_count"] == 0

    # Hallucinated / missing citation
    fake_res = tools.validate_evidence(["LOG-001", "FAKE-EVID-999"], blackboard_evidence)
    assert fake_res["all_valid"] is False
    assert "FAKE-EVID-999" in fake_res["missing_ids"]


def test_commander_tool_record_incident_decision():
    """Verify decision payload recording and required field enforcement."""
    tools = CommanderTools()

    # Missing mandatory field
    bad_res = tools.record_incident_decision({
        "incident_id": "INC-01",
        # missing likely_root_cause, mitigation_decision, decision_reason
    })
    assert bad_res["success"] is False
    assert "Missing required decision fields" in bad_res["error"]

    # Valid payload
    ok_res = tools.record_incident_decision({
        "incident_id": "INC-01",
        "likely_root_cause": "Worker deadlock",
        "mitigation_decision": "restart",
        "target_service": "payment-api",
        "decision_reason": "Logs show threads stuck in futex_wait",
        "confidence": 0.89
    })
    assert ok_res["success"] is True
    assert ok_res["decision"]["mitigation_decision"] == "restart"


# ==============================================================================
# Agent 6: Communication Agent Tools
# ==============================================================================

def test_communication_tool_retrieve_template():
    """Verify template retrieval by severity and status."""
    tools = CommunicationTools()
    tmpl = tools.retrieve_status_template("critical", "investigating")
    assert "{service}" in tmpl["headline_template"]


def test_communication_tool_generate_status_update():
    """Verify status update generation and safety invariant against false restoration claims."""
    tools = CommunicationTools()
    res = tools.generate_status_update(
        incident_id="INC-01",
        service_name="payment-api",
        symptom="500 Errors",
        severity="critical",
        status="investigating"
    )
    assert res["success"] is True
    msg = res["status_update"]["message"]
    assert "payment-api" in msg
    # Verify no false restoration claim while still investigating
    assert "fully restored" not in msg.lower()
