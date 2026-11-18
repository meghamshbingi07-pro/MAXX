import os
import re
from urllib.parse import urlparse


class DestructiveOperationBlocked(RuntimeError):
    """Raised when a destructive database operation is attempted against a non-test database."""
    pass


def is_disposable_test_database(db_url: str) -> tuple[bool, str]:
    """
    Validates whether a database URL points to a verified disposable test database.
    Returns (is_safe, reason).
    """
    if not db_url:
        return False, "Database URL is empty."

    # Parse database name safely without logging credentials
    # Match database name at the end of the URL path
    db_match = re.search(r"/([^/?]+)(\?.*)?$", db_url)
    db_name = db_match.group(1) if db_match else "unknown"

    # Explicit opt-in flag required
    allow_flag = os.getenv("ALLOW_DESTRUCTIVE_TESTS", "").lower() in ("1", "true", "yes")
    if not allow_flag:
        return False, (
            f"Explicit confirmation missing. Environment variable ALLOW_DESTRUCTIVE_TESTS=1 "
            f"must be set to execute destructive operations."
        )

    # Protected database names that must never be targeted destructively
    protected_names = {"maxx_db", "maxx", "postgres", "production", "prod"}
    if db_name.lower() in protected_names:
        return False, (
            f"Target database '{db_name}' is a protected development or production database name. "
            f"Destructive operations are strictly forbidden."
        )

    # Must contain test indicator
    if not (db_name.lower().endswith("_test") or "test" in db_name.lower() or "disposable" in db_name.lower()):
        return False, (
            f"Target database '{db_name}' does not contain a recognized test suffix ('_test' or 'test')."
        )

    return True, f"Verified disposable test database '{db_name}' with explicit opt-in."


def assert_disposable_database(db_url: str) -> None:
    """
    Fail-closed guard. Raises DestructiveOperationBlocked if db_url is not a verified disposable database.
    """
    is_safe, reason = is_disposable_test_database(db_url)
    if not is_safe:
        raise DestructiveOperationBlocked(
            f"\n[SAFETY BLOCKED] Destructive database operation refused!\n"
            f"Reason: {reason}\n"
            f"To run destructive test scripts, you must:\n"
            f"  1. Configure a dedicated test database (e.g. MAXX_TEST_DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/maxx_test_db)\n"
            f"  2. Set ALLOW_DESTRUCTIVE_TESTS=1\n"
        )
