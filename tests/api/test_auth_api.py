"""
API Tests for Authentication Endpoints (Layer 4 & Layer 6).
Tests login credential verification, JWT token issuance, session inspection,
and handling of expired, malformed, or invalid tokens.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
import jwt
import pytest
from fastapi.testclient import TestClient

from core.config import settings
from security.auth import (
    ROLE_ADMIN,
    ROLE_RESPONDER,
    ROLE_SRE,
    ROLE_STAKEHOLDER,
    SEED_USERS,
    create_access_token,
)


def test_login_success_all_roles(client: TestClient):
    """Verify that all pre-seeded user accounts can authenticate successfully."""
    credentials = [
        ("admin", "AdminSecret2026!", ROLE_ADMIN),
        ("commander", "CommanderSecret2026!", ROLE_RESPONDER),
        ("sre", "SreSecret2026!", ROLE_SRE),
        ("stakeholder", "StakeholderSecret2026!", ROLE_STAKEHOLDER),
    ]
    for username, password, expected_role in credentials:
        res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert res.status_code == 200, f"Login failed for {username}: {res.text}"
        data = res.json()
        assert data["token_type"] == "bearer"
        assert data["username"] == username
        assert data["role"] == expected_role
        assert "access_token" in data
        assert len(data["access_token"]) > 20


def test_login_invalid_password(client: TestClient):
    """Verify 401 Unauthorized when password does not match."""
    res = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "IncorrectPassword123!"}
    )
    assert res.status_code == 401
    assert "Incorrect username or password" in res.json()["detail"]


def test_login_nonexistent_user(client: TestClient):
    """Verify 401 Unauthorized when user does not exist in seed registry."""
    res = client.post(
        "/api/v1/auth/login",
        json={"username": "non_existent_ghost", "password": "AnyPassword!"}
    )
    assert res.status_code == 401
    assert "Incorrect username or password" in res.json()["detail"]


def test_get_me_with_valid_token(client: TestClient, responder_token: str):
    """Verify /auth/me returns the authenticated user payload."""
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {responder_token}"}
    )
    assert res.status_code == 200
    user_info = res.json()
    assert user_info["username"] == "commander"
    assert user_info["role"] == ROLE_RESPONDER
    assert user_info["email"] == "commander@incidentops.internal"


def test_get_me_with_expired_token(client: TestClient):
    """Verify 401 Unauthorized when token expiration timestamp is in the past."""
    # Create expired token (-10 minutes)
    expired_token = create_access_token(
        data={"sub": "commander", "username": "commander", "role": ROLE_RESPONDER},
        expires_delta=timedelta(minutes=-10)
    )
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert res.status_code == 401
    assert "Could not validate credentials" in res.json()["detail"]


def test_get_me_with_invalid_signature(client: TestClient):
    """Verify 401 Unauthorized when token is signed with an untrusted secret."""
    tampered_token = jwt.encode(
        {"sub": "admin", "role": ROLE_ADMIN, "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())},
        "wrong-untrusted-secret-key",
        algorithm="HS256"
    )
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tampered_token}"}
    )
    assert res.status_code == 401
    assert "Could not validate credentials" in res.json()["detail"]


def test_get_me_with_malformed_token_string(client: TestClient):
    """Verify 401 Unauthorized when Authorization header is malformed."""
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer this.is.garbage.token"}
    )
    assert res.status_code == 401
