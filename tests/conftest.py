"""
Shared Pytest Fixtures and Test Infrastructure for AI IncidentOps.
Provides isolated database instances, JWT token generation for all roles,
pre-configured TestClient fixtures, and mock telemetry helpers.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Generator
import pytest
from fastapi.testclient import TestClient

from core.config import settings
from core.incident_board import IncidentBoard
from core.orchestrator import IncidentOrchestrator
from api.main import app
import api.main as main_module
import api.routes.incidents as incidents_module
from security.auth import (
    ROLE_ADMIN,
    ROLE_RESPONDER,
    ROLE_SRE,
    ROLE_STAKEHOLDER,
    create_access_token,
)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[IncidentBoard, None, None]:
    """
    Creates an isolated SQLite database per test in tmp_path.
    Patches settings.DB_PATH, api.main, and api.routes.incidents.
    Prevents cross-test pollution and preserves development databases.
    """
    test_db_path = tmp_path / "test_incidentops.db"
    monkeypatch.setattr(settings, "DB_PATH", test_db_path)
    
    # Initialize fresh board and orchestrator for this test
    board = IncidentBoard(test_db_path)
    orchestrator = IncidentOrchestrator(board)
    
    monkeypatch.setattr(main_module, "board", board)
    monkeypatch.setattr(main_module, "orchestrator", orchestrator)
    monkeypatch.setattr(incidents_module, "board", board)
    monkeypatch.setattr(incidents_module, "orchestrator", orchestrator)
    
    yield board


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """FastAPI TestClient fixture."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_token() -> str:
    """JWT Token for Administrator role."""
    return create_access_token(
        data={"sub": "admin", "username": "admin", "role": ROLE_ADMIN}
    )


@pytest.fixture
def responder_token() -> str:
    """JWT Token for IncidentResponder role (Commander)."""
    return create_access_token(
        data={"sub": "commander", "username": "commander", "role": ROLE_RESPONDER}
    )


@pytest.fixture
def sre_token() -> str:
    """JWT Token for SREEngineer role."""
    return create_access_token(
        data={"sub": "sre", "username": "sre", "role": ROLE_SRE}
    )


@pytest.fixture
def stakeholder_token() -> str:
    """JWT Token for Stakeholder role (Read-only)."""
    return create_access_token(
        data={"sub": "stakeholder", "username": "stakeholder", "role": ROLE_STAKEHOLDER}
    )


@pytest.fixture
def auth_headers():
    """Helper factory to build Authorization headers for a given token."""
    def _headers(token: str) -> Dict[str, str]:
        return {"Authorization": f"Bearer {token}"}
    return _headers


@pytest.fixture
def sample_alert_payload() -> Dict[str, str]:
    """Standard valid alert payload for testing."""
    return {
        "service": "payment-api",
        "symptom": "HTTP 500 database pool exhaustion",
        "severity": "critical",
        "description": "Payment transactions failing with connection timeouts."
    }
