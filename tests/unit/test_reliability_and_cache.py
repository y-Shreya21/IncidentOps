"""
Unit Tests for Reliability, Idempotency, Caching, and Structured Logging (Layer 10, 11, 14).
Validates IdempotencyRegistry duplicate rejection, retry_with_backoff decorator,
CacheClient fallback and invalidation, and JSONFormatter structured output.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import pytest

from core.cache import CacheClient
from core.reliability import IdempotencyRegistry, retry_with_backoff
from core.structured_logger import JSONFormatter


@pytest.mark.asyncio
async def test_idempotency_registry_duplicate_filtering():
    """Verify idempotency registry prevents duplicate alert processing within TTL."""
    registry = IdempotencyRegistry(ttl_seconds=2)
    key = "alert:payment-api:db_timeout"

    # First check -> New key -> True
    first_res = await registry.check_and_set(key)
    assert first_res is True

    # Immediate duplicate check -> Duplicate -> False
    second_res = await registry.check_and_set(key)
    assert second_res is False

    # Different key -> True
    diff_res = await registry.check_and_set("alert:auth-service:500")
    assert diff_res is True


@pytest.mark.asyncio
async def test_retry_with_backoff_success_on_retry():
    """Verify retry_with_backoff successfully retries and returns on intermittent errors."""
    attempts = 0

    @retry_with_backoff(max_retries=3, initial_delay=0.01, backoff_factor=1.5)
    async def flaky_operation():
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise ConnectionResetError("Transient network blip")
        return "success"

    result = await flaky_operation()
    assert result == "success"
    assert attempts == 2


@pytest.mark.asyncio
async def test_retry_with_backoff_exhaustion():
    """Verify retry_with_backoff raises last exception after exceeding max_retries."""
    attempts = 0

    @retry_with_backoff(max_retries=3, initial_delay=0.01, backoff_factor=1.5)
    async def always_failing_operation():
        nonlocal attempts
        attempts += 1
        raise TimeoutError("Persistent timeout")

    with pytest.raises(TimeoutError):
        await always_failing_operation()

    assert attempts == 3


def test_cache_client_in_memory_get_set_invalidate():
    """Verify CacheClient in-memory caching, retrieval, TTL, and invalidation."""
    cache = CacheClient()
    key = "runbook:test_action"
    data = {"action": "restart", "risk": "low"}

    # Cache miss
    assert cache.get(key) is None

    # Cache set & hit
    cache.set(key, data, ttl_seconds=60)
    assert cache.get(key) == data

    # Invalidate
    cache.invalidate(key)
    assert cache.get(key) is None

    # Expired key
    cache.set("expired_key", "value", ttl_seconds=-1)
    assert cache.get("expired_key") is None


def test_structured_json_formatter():
    """Verify JSONFormatter emits valid structured JSON with metadata."""
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="ai_incidentops.test",
        level=logging.WARNING,
        pathname="test.py",
        lineno=42,
        msg="Database latency exceeded SLA",
        args=(),
        exc_info=None
    )
    record.incident_id = "INC-TEST-99"
    record.agent = "Logs Agent"
    record.tool = "analyze_log_patterns"
    record.duration_ms = 45.2

    output = formatter.format(record)
    parsed = json.loads(output)

    assert parsed["level"] == "WARNING"
    assert parsed["logger"] == "ai_incidentops.test"
    assert parsed["message"] == "Database latency exceeded SLA"
    assert parsed["incident_id"] == "INC-TEST-99"
    assert parsed["agent"] == "Logs Agent"
    assert parsed["tool"] == "analyze_log_patterns"
    assert parsed["duration_ms"] == 45.2
    assert "timestamp" in parsed
