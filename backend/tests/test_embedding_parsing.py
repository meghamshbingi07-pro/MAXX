import math
from app.services.memory_service import _parse_embedding, _cosine_sim


def test_parse_embedding_valid_formats():
    """Verify parsing of various valid embedding formats."""
    # Native list
    assert _parse_embedding([0.1, 0.2, 0.3]) == [0.1, 0.2, 0.3]
    # Tuple
    assert _parse_embedding((0.5, 0.6)) == [0.5, 0.6]
    # Bracketed string
    assert _parse_embedding("[0.1, 0.2, 0.3]") == [0.1, 0.2, 0.3]
    # Comma-separated string
    assert _parse_embedding("0.1, 0.2, 0.3") == [0.1, 0.2, 0.3]


def test_parse_embedding_edge_cases():
    """Verify robust handling of invalid, empty or malformed embeddings."""
    assert _parse_embedding(None) == []
    assert _parse_embedding("") == []
    assert _parse_embedding("   ") == []
    assert _parse_embedding("not a vector") == []
    assert _parse_embedding("[invalid, syntax") == []
    assert _parse_embedding(12345) == []


def test_cosine_similarity_accuracy():
    """Verify standard cosine similarity computation."""
    # Orthogonal vectors -> 0.0
    assert math.isclose(_cosine_sim([1.0, 0.0], [0.0, 1.0]), 0.0)

    # Identical vectors -> 1.0
    assert math.isclose(_cosine_sim([0.5, 0.5], [0.5, 0.5]), 1.0)

    # Opposite vectors -> -1.0
    assert math.isclose(_cosine_sim([1.0, 0.0], [-1.0, 0.0]), -1.0)


def test_cosine_similarity_dimension_mismatch_and_zeros():
    """Verify safe handling of vector length mismatch and zero vectors."""
    # Zero vector returns 0.0 without ZeroDivisionError
    assert _cosine_sim([0.0, 0.0], [1.0, 1.0]) == 0.0
    assert _cosine_sim([], [1.0, 1.0]) == 0.0
    assert _cosine_sim([1.0], None) == 0.0

    # Dimension mismatch truncates to min length safely
    assert math.isclose(_cosine_sim([1.0, 0.0, 99.0], [1.0, 0.0]), 1.0)


def test_vector_1024_dimension():
    """Verify 1024-dimension vector processing (mxbai-embed-large dimension)."""
    vec_a = [0.01] * 1024
    vec_b = [0.01] * 1024
    assert len(vec_a) == 1024
    assert math.isclose(_cosine_sim(vec_a, vec_b), 1.0)
