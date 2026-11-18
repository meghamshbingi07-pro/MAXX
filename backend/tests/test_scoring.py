import math
from datetime import datetime, timedelta
import pytest

from app.core.config import settings
from app.services.memory_service import (
    compute_retrieval_score,
    compute_importance_from_salience,
)


def test_scoring_weights_sum_to_one():
    """Verify that the 5 canonical retrieval weights sum to 1.0 (ADR-017)."""
    total = (
        settings.WEIGHT_SIMILARITY
        + settings.WEIGHT_SALIENCE
        + settings.WEIGHT_IMPORTANCE
        + settings.WEIGHT_RETRIEVAL_COUNT
        + settings.WEIGHT_RECENCY
    )
    assert math.isclose(total, 1.0, rel_tol=1e-5), f"Weights must sum to 1.0, got {total}"
    assert settings.WEIGHT_SIMILARITY == 0.55
    assert settings.WEIGHT_SALIENCE == 0.15
    assert settings.WEIGHT_IMPORTANCE == 0.15
    assert settings.WEIGHT_RETRIEVAL_COUNT == 0.10
    assert settings.WEIGHT_RECENCY == 0.05


def test_importance_exponential_normalization():
    """Verify importance score calculation: 1 - exp(-importance / 5.0)."""
    now = datetime.now()

    # importance = 0
    score_0, comp_0 = compute_retrieval_score(similarity=1.0, importance=0.0, last_accessed=now, now=now)
    assert comp_0["importance"] == 0.0

    # importance = 5.0 -> 1 - exp(-1.0) ≈ 0.6321
    score_5, comp_5 = compute_retrieval_score(similarity=1.0, importance=5.0, last_accessed=now, now=now)
    expected_5 = round(1.0 - math.exp(-1.0), 4)
    assert comp_5["importance"] == expected_5

    # importance = 10.0 -> 1 - exp(-2.0) ≈ 0.8647
    score_10, comp_10 = compute_retrieval_score(similarity=1.0, importance=10.0, last_accessed=now, now=now)
    expected_10 = round(1.0 - math.exp(-2.0), 4)
    assert comp_10["importance"] == expected_10


def test_retrieval_count_exponential_normalization():
    """Verify retrieval count score calculation: 1 - exp(-retrieval_count / 3.0)."""
    now = datetime.now()

    # retrieval_count = 0
    _, comp_0 = compute_retrieval_score(similarity=1.0, retrieval_count=0, last_accessed=now, now=now)
    assert comp_0["retrieval_count"] == 0.0

    # retrieval_count = 3 -> 1 - exp(-1.0) ≈ 0.6321
    _, comp_3 = compute_retrieval_score(similarity=1.0, retrieval_count=3, last_accessed=now, now=now)
    expected_3 = round(1.0 - math.exp(-1.0), 4)
    assert comp_3["retrieval_count"] == expected_3


def test_recency_24h_half_life():
    """Verify recency score calculation with 24-hour half-life."""
    now = datetime.now()

    # Accessed just now: hours=0 -> score=1.0
    _, comp_now = compute_retrieval_score(similarity=1.0, last_accessed=now, now=now)
    assert comp_now["recency"] == 1.0

    # Accessed 24 hours ago: hours=24 -> score=0.5
    time_24h_ago = now - timedelta(hours=24)
    _, comp_24h = compute_retrieval_score(similarity=1.0, last_accessed=time_24h_ago, now=now)
    assert math.isclose(comp_24h["recency"], 0.5, abs_tol=1e-3)

    # Accessed 48 hours ago: hours=48 -> score=0.25
    time_48h_ago = now - timedelta(hours=48)
    _, comp_48h = compute_retrieval_score(similarity=1.0, last_accessed=time_48h_ago, now=now)
    assert math.isclose(comp_48h["recency"], 0.25, abs_tol=1e-3)


def test_score_range_and_clamping():
    """Verify that composite retrieval score remains bounded in [0.0, 1.0]."""
    now = datetime.now()

    # Minimum possible components
    min_score, _ = compute_retrieval_score(
        similarity=0.0,
        salience=0.0,
        importance=0.0,
        retrieval_count=0,
        last_accessed=now - timedelta(days=365),
        now=now,
    )
    assert 0.0 <= min_score <= 1.0

    # Maximum possible components
    max_score, _ = compute_retrieval_score(
        similarity=1.0,
        salience=1.0,
        importance=100.0,
        retrieval_count=100,
        last_accessed=now,
        now=now,
    )
    assert 0.0 <= max_score <= 1.0
    assert max_score <= 1.0


def test_missing_and_none_values():
    """Verify safe calculation when values are None or missing."""
    score, comp = compute_retrieval_score(
        similarity=0.8,
        salience=None,
        importance=None,
        retrieval_count=None,
        last_accessed=None,
    )
    assert 0.0 <= score <= 1.0
    assert comp["salience"] == 0.0
    assert comp["importance"] == 0.0
    assert comp["retrieval_count"] == 0.0
    assert comp["recency"] == 1.0  # default when no access history


def test_importance_from_salience():
    """Verify type multipliers for compute_importance_from_salience."""
    assert compute_importance_from_salience(0.8, "goal") == round(0.8 * 1.15, 2)
    assert compute_importance_from_salience(0.8, "preference") == round(0.8 * 1.10, 2)
    assert compute_importance_from_salience(0.8, "project") == round(0.8 * 1.08, 2)
    assert compute_importance_from_salience(0.8, "fact") == round(0.8 * 1.05, 2)
    assert compute_importance_from_salience(0.8, "general") == round(0.8 * 1.00, 2)
    # Capped at 5.0
    assert compute_importance_from_salience(10.0, "goal") == 5.0


@pytest.mark.asyncio
async def test_strict_similarity_gating_blocks_high_importance_low_similarity():
    """
    ADR-019 Strict Similarity Gating Test:
    Verify that a memory with high importance/retrieval_count is excluded
    when its similarity is below the similarity threshold (no backdoor).
    """
    from unittest.mock import AsyncMock, MagicMock, patch
    from app.services.memory_service import MemoryService

    memory_service = MemoryService()

    # Memory with low similarity (0.40) below threshold (0.55), but MAX importance (10.0)
    mock_db = AsyncMock()
    mock_mapping = {
        "id": 99,
        "content": "Irrelevant memory with very high importance",
        "memory_type": "general",
        "salience": 1.0,
        "importance": 10.0,
        "retrieval_count": 50,
        "last_accessed": None,
        "created_at": None,
        "embedding": "[0.1, 0.2]",
        "distance": 0.60,  # similarity = 1.0 - 0.60 = 0.40
    }
    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = [mock_mapping]
    mock_db.execute.return_value = mock_result

    with patch.object(memory_service, "generate_embedding", new=AsyncMock(return_value=[0.1, 0.2])):
        ranked, debug = await memory_service.search_memories(
            query="quantum physics",
            db=mock_db,
            similarity_threshold=0.55,  # threshold is 0.55, similarity is 0.40
        )

    # Must be empty because similarity 0.40 < threshold 0.55
    assert len(ranked) == 0, "ADR-019 violation: candidate below threshold was allowed through backdoor!"

