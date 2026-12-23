"""
Unit Tests for Phase 7: External RAG-as-a-Service API Keys & Rate Limiting
"""

import uuid

from app.core.rate_limiter import SlidingWindowRateLimiter
from app.core.security import generate_api_key, hash_token
from app.schemas.api_key import ApiKeyScope


class TestApiKeySecurity:
    def test_generate_api_key_format_and_prefix(self):
        raw_key, prefix, key_hash = generate_api_key()

        # Check prefix format
        assert prefix.startswith("rf_live_")
        assert len(prefix) == 16  # "rf_live_" (8) + 8 hex chars = 16

        # Check raw_key format
        assert raw_key.startswith(prefix + "_")
        assert len(raw_key) > 50

        # Check SHA-256 hash match
        assert key_hash == hash_token(raw_key)
        assert len(key_hash) == 64

    def test_generate_api_key_uniqueness(self):
        keys = [generate_api_key() for _ in range(20)]
        raw_keys = [k[0] for k in keys]
        prefixes = [k[1] for k in keys]
        hashes = [k[2] for k in keys]

        assert len(set(raw_keys)) == 20
        assert len(set(prefixes)) == 20
        assert len(set(hashes)) == 20


class TestSlidingWindowRateLimiter:
    def setup_method(self):
        self.limiter = SlidingWindowRateLimiter()
        self.key_id = f"test-key-{uuid.uuid4()}"

    def test_requests_within_rpm_limit_allowed(self):
        for _ in range(5):
            res = self.limiter.check_and_record(self.key_id, limit_rpm=5, limit_rpd=100)
            assert res.allowed is True

        assert res.remaining == 0

    def test_requests_exceeding_rpm_limit_rejected_with_retry_after(self):
        current = 1000.0
        # Exhaust 5 RPM
        for _ in range(5):
            self.limiter.check_and_record(
                self.key_id, limit_rpm=5, limit_rpd=100, current_time=current
            )

        # 6th request should fail
        rejected = self.limiter.check_and_record(
            self.key_id, limit_rpm=5, limit_rpd=100, current_time=current
        )
        assert rejected.allowed is False
        assert rejected.remaining == 0
        assert rejected.retry_after_seconds > 0

    def test_requests_exceeding_rpd_limit_rejected(self):
        current = 1000.0
        # Set limit_rpd = 3
        for _ in range(3):
            res = self.limiter.check_and_record(
                self.key_id, limit_rpm=10, limit_rpd=3, current_time=current
            )
            assert res.allowed is True

        rejected = self.limiter.check_and_record(
            self.key_id, limit_rpm=10, limit_rpd=3, current_time=current
        )
        assert rejected.allowed is False
        assert rejected.retry_after_seconds > 0

    def test_sliding_window_eviction_after_time_elapsed(self):
        start = 1000.0
        # Hit minute limit
        for _ in range(3):
            self.limiter.check_and_record(
                self.key_id, limit_rpm=3, limit_rpd=100, current_time=start
            )

        rejected = self.limiter.check_and_record(
            self.key_id, limit_rpm=3, limit_rpd=100, current_time=start
        )
        assert rejected.allowed is False

        # Advance time by 61 seconds
        future = start + 61.0
        res = self.limiter.check_and_record(
            self.key_id, limit_rpm=3, limit_rpd=100, current_time=future
        )
        assert res.allowed is True
        assert res.remaining == 2

    def test_reset_clears_records(self):
        for _ in range(3):
            self.limiter.check_and_record(self.key_id, limit_rpm=3, limit_rpd=10)

        self.limiter.reset(self.key_id)
        res = self.limiter.check_and_record(self.key_id, limit_rpm=3, limit_rpd=10)
        assert res.allowed is True
        assert res.remaining == 2


class TestApiKeyScopes:
    def test_valid_scopes_constants(self):
        assert ApiKeyScope.RAG_QUERY == "rag:query"
        assert ApiKeyScope.DOCUMENTS_READ == "documents:read"
        assert ApiKeyScope.DOCUMENTS_WRITE == "documents:write"
        assert ApiKeyScope.KB_READ == "kb:read"
        assert len(ApiKeyScope.ALL_SCOPES) == 4
