import logging
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from app.core.config import settings
from app.models.memory import Memory
from app.services.memory_service import MemoryService


@pytest.mark.asyncio
async def test_normal_retrieval_logging_omits_raw_memory_content(caplog):
    """
    Verify that standard retrieval logging emits ONLY metadata (ID, scores, counts)
    and strictly omits the raw text content of stored memories (Phase 4 Privacy Requirement).
    """
    memory_service = MemoryService()
    sensitive_content = "CONFIDENTIAL_USER_MEMORY_SECRET_TEXT_12345"

    dummy_memory = Memory(
        id=42,
        content=sensitive_content,
        memory_type="preference",
        salience=0.8,
        importance=2.0,
        retrieval_count=1,
    )

    # Mock DB execute to return this memory with distance 0.1 (similarity 0.9, passes threshold)
    mock_db = AsyncMock()
    mock_mapping = {
        "id": 42,
        "content": sensitive_content,
        "memory_type": "preference",
        "salience": 0.8,
        "importance": 2.0,
        "retrieval_count": 1,
        "last_accessed": None,
        "created_at": None,
        "embedding": "[0.1, 0.2]",
        "distance": 0.1,
    }
    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = [mock_mapping]
    mock_db.execute.return_value = mock_result

    with patch.object(memory_service, "generate_embedding", new=AsyncMock(return_value=[0.1, 0.2])):
        with caplog.at_level(logging.DEBUG):
            # Ensure debug raw content is disabled (default)
            with patch.object(settings, "DEBUG_LOG_RAW_CONTENT", False):
                ranked, debug = await memory_service.search_memories(
                    query="test query",
                    db=mock_db,
                    similarity_threshold=0.5,
                )

    # Check caplog output
    full_log_text = caplog.text

    # 1. Assert the sensitive text is NOT anywhere in the log output
    assert sensitive_content not in full_log_text, "Privacy breach: raw memory text was found in application logs!"

    # 2. Assert that useful metadata IS present (e.g. candidate count, ID, type)
    assert "evaluated=" in full_log_text or "id=42" in full_log_text
    assert len(ranked) == 1
