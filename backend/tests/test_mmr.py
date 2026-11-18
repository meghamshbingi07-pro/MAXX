from app.services.context_service import ContextService


def test_mmr_selects_diverse_candidates():
    """Verify MMR penalizes redundant candidates and promotes diverse ones."""
    context_service = ContextService()

    # Candidate 1: High retrieval score, embedding along axis X
    c1 = {
        "id": 1,
        "retrieval_score": 0.95,
        "parsed_embedding": [1.0, 0.0, 0.0],
    }
    # Candidate 2: Almost identical to C1 (high similarity to C1), score 0.90
    c2 = {
        "id": 2,
        "retrieval_score": 0.90,
        "parsed_embedding": [0.99, 0.01, 0.0],
    }
    # Candidate 3: Orthogonal to C1 (diverse), score 0.82
    c3 = {
        "id": 3,
        "retrieval_score": 0.82,
        "parsed_embedding": [0.0, 1.0, 0.0],
    }

    candidates = [c1, c2, c3]
    # With mmr_lambda = 0.5 and limit = 2:
    # 1st pick: c1 (highest retrieval score 0.95)
    # 2nd pick:
    #   c2 score: 0.5 * 0.90 - 0.5 * ~1.0 ≈ 0.45 - 0.50 = -0.05
    #   c3 score: 0.5 * 0.82 - 0.5 * 0.0 ≈ 0.41 - 0.00 = +0.41
    # -> c3 should be selected second instead of near-duplicate c2!
    selected = context_service._apply_mmr(candidates=candidates, mmr_lambda=0.5, mmr_limit=2)

    assert len(selected) == 2
    assert selected[0]["id"] == 1
    assert selected[1]["id"] == 3, "MMR should pick diverse candidate 3 over redundant candidate 2"


def test_mmr_respects_limit():
    """Verify MMR stops when mmr_limit is reached."""
    context_service = ContextService()
    candidates = [
        {"id": i, "retrieval_score": 0.5 + i * 0.05, "parsed_embedding": [1.0, 0.0]}
        for i in range(10)
    ]
    selected = context_service._apply_mmr(candidates=candidates, mmr_lambda=0.6, mmr_limit=3)
    assert len(selected) == 3


def test_mmr_handles_empty_or_small_pools():
    """Verify MMR handles empty pools or pools smaller than mmr_limit."""
    context_service = ContextService()
    assert context_service._apply_mmr([], 0.6, 5) == []

    single = [{"id": 1, "retrieval_score": 0.8, "parsed_embedding": [1.0, 0.0]}]
    assert len(context_service._apply_mmr(single, 0.6, 5)) == 1
