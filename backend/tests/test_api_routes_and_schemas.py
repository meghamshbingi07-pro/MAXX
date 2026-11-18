from app.main import app
from app.api.routes.chat import ChatRequest
import pytest


def test_registered_routes_match_expected_api():
    """Verify that actual FastAPI routes match the real registered endpoints."""
    routes = []
    for route in app.routes:
        methods = getattr(route, "methods", None)
        path = getattr(route, "path", None)
        if methods and path:
            for m in methods:
                if m not in ("HEAD", "OPTIONS"):
                    routes.append((m, path))

    # Core registered routes
    expected_routes = [
        ("GET", "/"),
        ("GET", "/health"),
        ("GET", "/db-test"),
        ("POST", "/chat"),
        ("POST", "/conversation"),
        ("POST", "/conversation/{conversation_id}/message"),
        ("GET", "/conversation/{conversation_id}/messages"),
        ("POST", "/memory/store"),
        ("GET", "/memory/search"),
    ]

    for expected in expected_routes:
        assert expected in routes, f"Expected route {expected} not registered in FastAPI app!"

    # Verify stale/incorrect README routes do NOT exist
    stale_routes = [
        ("POST", "/chat/send"),
        ("POST", "/memory/save"),
        ("GET", "/memory/list"),
    ]
    for stale in stale_routes:
        assert stale not in routes, f"Stale route {stale} unexpectedly registered!"


def test_chat_request_schema():
    """Verify ChatRequest Pydantic schema validation."""
    req1 = ChatRequest(message="Test query")
    assert req1.message == "Test query"
    assert req1.conversation_id is None

    req2 = ChatRequest(message="Followup query", conversation_id=42)
    assert req2.conversation_id == 42
