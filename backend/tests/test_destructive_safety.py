import os
from unittest.mock import patch
import pytest

from app.core.test_safety import (
    is_disposable_test_database,
    assert_disposable_database,
    DestructiveOperationBlocked,
)


def test_destructive_guard_blocks_empty_url():
    is_safe, reason = is_disposable_test_database("")
    assert not is_safe
    assert "empty" in reason.lower()

    with pytest.raises(DestructiveOperationBlocked):
        assert_disposable_database("")


def test_destructive_guard_blocks_without_allow_flag():
    with patch.dict(os.environ, {"ALLOW_DESTRUCTIVE_TESTS": "0"}):
        is_safe, reason = is_disposable_test_database("postgresql+asyncpg://user:pass@localhost:5432/my_test_db")
        assert not is_safe
        assert "explicit confirmation missing" in reason.lower()

        with pytest.raises(DestructiveOperationBlocked):
            assert_disposable_database("postgresql+asyncpg://user:pass@localhost:5432/my_test_db")


def test_destructive_guard_blocks_development_database_even_with_flag():
    """Even if ALLOW_DESTRUCTIVE_TESTS=1, protected databases like maxx_db must be blocked."""
    with patch.dict(os.environ, {"ALLOW_DESTRUCTIVE_TESTS": "1"}):
        # Development database 'maxx_db'
        is_safe, reason = is_disposable_test_database("postgresql+asyncpg://user:pass@localhost:5432/maxx_db")
        assert not is_safe
        assert "protected" in reason.lower()

        with pytest.raises(DestructiveOperationBlocked):
            assert_disposable_database("postgresql+asyncpg://user:pass@localhost:5432/maxx_db")

        # Production database
        is_safe, _ = is_disposable_test_database("postgresql+asyncpg://user:pass@localhost:5432/production")
        assert not is_safe


def test_destructive_guard_allows_verified_disposable_test_database():
    """When both ALLOW_DESTRUCTIVE_TESTS=1 and a test DB suffix are present, execution is permitted."""
    with patch.dict(os.environ, {"ALLOW_DESTRUCTIVE_TESTS": "1"}):
        is_safe, reason = is_disposable_test_database("postgresql+asyncpg://user:pass@localhost:5432/maxx_disposable_test")
        assert is_safe
        assert "verified" in reason.lower()

        # Should not raise
        assert_disposable_database("postgresql+asyncpg://user:pass@localhost:5432/maxx_disposable_test")
