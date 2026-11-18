from app.services.memory_intent_service import MemoryIntentService


def test_intent_detection():
    service = MemoryIntentService()

    # Goals
    assert service.detect_intent("What are my goals for this quarter?") == "goals"
    assert service.detect_intent("Remind me of my goal") == "goals"

    # Preferences
    assert service.detect_intent("What are my preferences regarding coding?") == "preferences"
    assert service.detect_intent("My preference is python") == "preferences"

    # Self-Summary
    assert service.detect_intent("What do you know about me?") == "self_summary"
    assert service.detect_intent("tell me about me") == "self_summary"
    assert service.detect_intent("summarize me") == "self_summary"
    assert service.detect_intent("who am i") == "self_summary"

    # Project
    assert service.detect_intent("What is MAXX?") == "project"
    assert service.detect_intent("tell me about maxx architecture") == "project"

    # General
    assert service.detect_intent("How does postgres vector indexing work?") == "general"
    assert service.detect_intent("Write a binary search algorithm in Python") == "general"
