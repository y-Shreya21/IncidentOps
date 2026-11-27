"""
Unit Tests for IncidentBoard Blackboard Architecture (Layer 6 & Layer 7).
Validates Blackboard CRUD operations, state transitions, postmortem generation,
and concurrent thread-safe writes.
"""

from __future__ import annotations

import concurrent.futures
from pathlib import Path
import pytest

from core.incident_board import IncidentBoard
from core.schemas import (
    CommanderDecision,
    EvidenceItem,
    IncidentSeverity,
    IncidentStatus,
    MitigationProposal,
    StatusUpdate,
)


def test_board_incident_creation_and_retrieval(tmp_path: Path):
    """Verify incident creation and field population."""
    db_file = tmp_path / "board_unit.db"
    board = IncidentBoard(db_file)

    inc = board.create_incident(
        service="payment-api",
        symptom="DB pool timeout",
        severity=IncidentSeverity.CRITICAL,
        description="Checkout failing with 500"
    )
    assert inc.incident_id.startswith("INC-")
    assert inc.service == "payment-api"
    assert inc.status == IncidentStatus.INVESTIGATING

    fetched = board.get_incident(inc.incident_id)
    assert fetched is not None
    assert fetched.incident_id == inc.incident_id
    assert fetched.symptom == "DB pool timeout"


def test_board_post_evidence_and_proposals(tmp_path: Path):
    """Verify evidence items and mitigation proposals post to Blackboard."""
    db_file = tmp_path / "board_evidence.db"
    board = IncidentBoard(db_file)
    inc = board.create_incident("auth-service", "Token validation failure")
    inc_id = inc.incident_id

    # Post evidence
    ev = EvidenceItem(
        evidence_id="EVID-001",
        agent="Logs Agent",
        finding="Segfault in worker",
        service="auth-service",
        evidence_source="logs/auth.log",
        evidence_timestamp="2026-11-02T10:00:00Z",
    )
    board.post_evidence(inc_id, ev)

    # Post proposal
    prop = MitigationProposal(
        proposal_id="PROP-001",
        agent="Mitigation Agent",
        proposed_action="restart",
        target_service="auth-service",
        reason="Recover from segfault",
        supporting_evidence=["EVID-001"],
        risk_level="low",
    )
    board.post_mitigation_proposal(inc_id, prop)

    updated = board.get_incident(inc_id)
    assert len(updated.evidence) == 1
    assert updated.evidence[0].evidence_id == "EVID-001"
    assert len(updated.mitigation_proposals) == 1
    assert updated.mitigation_proposals[0].proposal_id == "PROP-001"


def test_board_record_decision_and_status_update(tmp_path: Path):
    """Verify decision and status update persistence."""
    db_file = tmp_path / "board_decisions.db"
    board = IncidentBoard(db_file)
    inc = board.create_incident("checkout", "Order placement timeout")
    inc_id = inc.incident_id

    dec = CommanderDecision(
        incident_id=inc_id,
        likely_root_cause="Database deadlock",
        mitigation_decision="restart",
        target_service="postgres",
        decision_reason="Confirmed in database logs",
        decision_status="recommended",
        incident_status=IncidentStatus.MITIGATING,
        confidence=0.92,
    )
    board.record_decision(inc_id, dec)

    update = StatusUpdate(
        update_id="UPD-001",
        incident_id=inc_id,
        severity=IncidentSeverity.CRITICAL,
        status=IncidentStatus.MITIGATING,
        timestamp="2026-11-02T10:05:00Z",
        headline="Mitigation in progress",
        message="Restarting payment database to release deadlocks."
    )
    board.post_status_update(inc_id, update)

    updated = board.get_incident(inc_id)
    assert updated.decision is not None
    assert updated.decision.confidence == 0.92
    assert len(updated.status_updates) == 1
    assert updated.status_updates[0].headline == "Mitigation in progress"


def test_board_generate_postmortem(tmp_path: Path):
    """Verify postmortem report synthesis from Blackboard state."""
    db_file = tmp_path / "board_pm.db"
    board = IncidentBoard(db_file)
    inc = board.create_incident("payment-api", "Latency spike")
    inc_id = inc.incident_id

    board.record_decision(inc_id, CommanderDecision(
        incident_id=inc_id,
        likely_root_cause="CPU saturation",
        mitigation_decision="restart",
        target_service="payment-api",
        decision_reason="Worker exhaustion",
        decision_status="recommended",
        incident_status=IncidentStatus.MITIGATED,
        confidence=0.89,
    ))

    pm = board.generate_postmortem(inc_id)
    assert pm is not None
    assert pm.incident_id == inc_id
    assert pm.likely_root_cause == "CPU saturation"
    assert pm.commander_decision == "restart"


def test_board_concurrent_multi_thread_writes(tmp_path: Path):
    """Verify thread safety when multiple worker threads write simultaneously to SQLite."""
    db_file = tmp_path / "board_concurrent.db"
    board = IncidentBoard(db_file)
    inc = board.create_incident("concurrent-svc", "Concurrency stress test")
    inc_id = inc.incident_id

    def worker(worker_id: int):
        for j in range(5):
            ev = EvidenceItem(
                evidence_id=f"EV-W{worker_id}-{j}",
                agent=f"Worker-{worker_id}",
                finding=f"Telemetry sample {j} from worker {worker_id}",
                service="concurrent-svc",
                evidence_source="telemetry",
                evidence_timestamp="2026-11-02T10:00:00Z",
            )
            board.post_evidence(inc_id, ev)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(worker, i) for i in range(8)]
        concurrent.futures.wait(futures)

    # 8 workers * 5 items = 40 evidence items
    updated = board.get_incident(inc_id)
    assert len(updated.evidence) == 40
