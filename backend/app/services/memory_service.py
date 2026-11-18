import ast
import logging
import math
from datetime import datetime

import httpx
from sqlalchemy import text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.memory import Memory

logger = logging.getLogger(__name__)


def _parse_embedding(value) -> list[float]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [float(x) for x in value]
    if isinstance(value, str):
        text_val = value.strip()
        if not text_val:
            return []
        try:
            parsed = ast.literal_eval(text_val)
            if isinstance(parsed, (list, tuple)):
                return [float(x) for x in parsed]
        except (ValueError, SyntaxError):
            pass
        try:
            return [float(x) for x in text_val.split(",") if x.strip()]
        except ValueError:
            return []
    return []


def _cosine_sim(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0

    if len(a) != len(b):
        size = min(len(a), len(b))
        a = a[:size]
        b = b[:size]

    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def compute_importance_from_salience(salience: float, memory_type: str = "general") -> float:
    base = max(salience, 0.0)
    type_multiplier = {
        "goal": 1.15,
        "preference": 1.10,
        "project": 1.08,
        "fact": 1.05,
        "general": 1.0,
    }.get(memory_type, 1.0)
    return round(min(base * type_multiplier, 5.0), 2)


def compute_retrieval_score(
    similarity: float,
    salience: float = 0.0,
    importance: float = 0.0,
    retrieval_count: int = 0,
    last_accessed: datetime | None = None,
    now: datetime | None = None,
) -> tuple[float, dict[str, float]]:
    """
    Canonical 5-component retrieval ranking formula (ADR-017, ADR-018):
    - similarity_score (weight 0.55): semantic relevance
    - salience_score (weight 0.15): extraction salience (0.0 to 1.0)
    - importance_score (weight 0.15): exponential normalization 1 - exp(-importance / 5.0)
    - retrieval_count_score (weight 0.10): exponential normalization 1 - exp(-retrieval_count / 3.0)
    - recency_score (weight 0.05): half-life decay exp(-lambda * hours_since_access), 24h half-life
    """
    similarity_score = max(0.0, min(1.0, float(similarity)))
    salience_score = max(0.0, min(1.0, float(salience or 0.0)))

    # Exponential normalization for importance (saturates smoothly around 5.0)
    importance_raw = max(0.0, float(importance or 0.0))
    importance_score = 1.0 - math.exp(-importance_raw / 5.0)

    # Exponential normalization for retrieval frequency (saturates smoothly around 3-6 retrievals)
    retrieval_count_raw = max(0, int(retrieval_count or 0))
    retrieval_count_score = 1.0 - math.exp(-retrieval_count_raw / 3.0)

    # 24-hour half-life exponential decay for recency
    if last_accessed:
        if now is None:
            now = datetime.now()
        # Handle naive vs aware datetime safely if needed
        delta_seconds = max(0.0, (now - last_accessed).total_seconds())
        hours_since_access = delta_seconds / 3600.0
    else:
        hours_since_access = 0.0

    half_life_hours = getattr(settings, "RECENCY_HALF_LIFE_HOURS", 24.0)
    decay_lambda = math.log(2) / max(half_life_hours, 1.0)
    recency_score = math.exp(-decay_lambda * hours_since_access)

    w_sim = getattr(settings, "WEIGHT_SIMILARITY", 0.55)
    w_sal = getattr(settings, "WEIGHT_SALIENCE", 0.15)
    w_imp = getattr(settings, "WEIGHT_IMPORTANCE", 0.15)
    w_cnt = getattr(settings, "WEIGHT_RETRIEVAL_COUNT", 0.10)
    w_rec = getattr(settings, "WEIGHT_RECENCY", 0.05)

    composite_score = (
        w_sim * similarity_score
        + w_sal * salience_score
        + w_imp * importance_score
        + w_cnt * retrieval_count_score
        + w_rec * recency_score
    )
    clamped_score = max(0.0, min(1.0, composite_score))

    components = {
        "similarity": round(similarity_score, 4),
        "salience": round(salience_score, 4),
        "importance": round(importance_score, 4),
        "retrieval_count": round(retrieval_count_score, 4),
        "recency": round(recency_score, 4),
    }

    return round(clamped_score, 4), components


class MemoryService:
    def __init__(self):
        self.embed_url = f"{settings.OLLAMA_BASE_URL}/api/embeddings"
        self.embed_model = settings.OLLAMA_EMBED_MODEL
        self.dedup_threshold = settings.DEDUP_THRESHOLD

    async def generate_embedding(self, content: str) -> list[float]:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.embed_url,
                json={"model": self.embed_model, "prompt": content},
                timeout=30.0,
            )
            response.raise_for_status()
            return response.json()["embedding"]

    async def store_memory(
        self,
        content: str,
        memory_type: str = "general",
        conversation_id: int | None = None,
        salience: float = 0.0,
        importance: float = 1.0,
        db: AsyncSession = None,
    ) -> dict:
        embedding = await self.generate_embedding(content)
        embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"
        duplicate_check = await db.execute(
            text(
                "SELECT *, "
                "embedding <=> CAST(:embedding AS vector) AS distance "
                "FROM memories "
                "ORDER BY distance ASC "
                "LIMIT 1"
            ),
            {"embedding": embedding_str},
        )
        existing = duplicate_check.mappings().first()

        if existing and existing["distance"] < self.dedup_threshold:
            # reinforce importance on duplicate detection
            await db.execute(
                text(
                    "UPDATE memories SET importance = COALESCE(importance, 0) + :inc WHERE id = :id"
                ),
                {"inc": 1.0, "id": existing["id"]},
            )
            await db.commit()

            updated = await db.execute(
                text(
                    "SELECT id, content, memory_type, salience, importance, retrieval_count, last_accessed, created_at FROM memories WHERE id = :id"
                ),
                {"id": existing["id"]},
            )
            row = updated.mappings().first()

            return {
                "status": "duplicate",
                "id": row["id"],
                "content": row["content"],
                "memory_type": row["memory_type"],
                "salience": row["salience"],
                "importance": row["importance"],
                "retrieval_count": row["retrieval_count"],
                "last_accessed": row["last_accessed"],
                "created_at": row["created_at"],
                "distance": existing["distance"],
            }

        memory = Memory(
            content=content,
            memory_type=memory_type,
            conversation_id=conversation_id,
            embedding=embedding,
            salience=salience,
            importance=importance,
        )
        db.add(memory)
        await db.commit()
        await db.refresh(memory)

        return {
            "status": "stored",
            "id": memory.id,
            "content": memory.content,
            "memory_type": memory.memory_type,
        }

    async def search_memories(
        self,
        query: str,
        db: AsyncSession,
        limit: int = 20,
        similarity_threshold: float = 0.55,
        memory_types: list[str] | None = None,
        mmr_limit: int | None = None,
        skip_mmr: bool = True,
    ):
        query_embedding = await self.generate_embedding(query)
        embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

        result = await db.execute(
            text(
                """
            SELECT *,
                   embedding <=> CAST(:embedding AS vector) AS distance
            FROM memories
            ORDER BY distance ASC
            LIMIT :limit
            """
            ),
            {
                "embedding": embedding_str,
                "limit": limit,
            },
        )

        rows = result.mappings().all()
        debug_memories = []
        ranked_memories = []
        now = datetime.now()

        for row in rows:
            memory_data = dict(row)
            distance = float(memory_data.pop("distance", 0.0))
            memory = Memory(**memory_data)
            memory_type = getattr(memory, "memory_type", "general")
            if memory_types and memory_type not in memory_types:
                continue

            similarity_score = 1.0 - distance

            # ADR-019: Strict Similarity Gating
            # Relevance must be validated before ranking. Only memories meeting the
            # semantic similarity threshold enter the candidate pool. Ranking signals
            # cannot override failed semantic relevance.
            if similarity_score < similarity_threshold:
                continue

            salience = float(getattr(memory, "salience", 0.0) or 0.0)
            importance = float(getattr(memory, "importance", 0.0) or 0.0)
            retrieval_count = int(getattr(memory, "retrieval_count", 0) or 0)
            last_accessed = getattr(memory, "last_accessed", None) or getattr(memory, "created_at", None)

            retrieval_score, components = compute_retrieval_score(
                similarity=similarity_score,
                salience=salience,
                importance=importance,
                retrieval_count=retrieval_count,
                last_accessed=last_accessed,
                now=now,
            )

            parsed_embedding = _parse_embedding(getattr(memory, "embedding", None))
            item = {
                "object_type": "memory",
                "memory": memory,
                "similarity": similarity_score,
                "retrieval_score": retrieval_score,
                "parsed_embedding": parsed_embedding,
                "components": components,
            }
            ranked_memories.append(item)

            debug_memories.append({
                "id": memory.id,
                "content": memory.content,
                "memory_type": memory.memory_type,
                "similarity": round(similarity_score, 4),
                "retrieval_score": round(retrieval_score, 4),
                "salience": salience,
                "importance": importance,
                "retrieval_count": retrieval_count,
                "last_accessed": str(last_accessed) if last_accessed else None,
                "components": components,
            })

        # Rank candidates by multi-factor retrieval score descending
        ranked_memories.sort(
            key=lambda x: x["retrieval_score"],
            reverse=True,
        )

        passed_ids = [item["memory"].id for item in ranked_memories]

        if passed_ids:
            await db.execute(
                update(Memory)
                .where(Memory.id.in_(passed_ids))
                .values(
                    retrieval_count=Memory.retrieval_count + 1,
                    last_accessed=datetime.now(),
                )
            )
            await db.commit()

        # Privacy-Safe Logging (Phase 4):
        # Never log raw memory text to standard output or default application logs.
        # Structured metadata (counts, IDs, scores) only.
        logger.info(
            "Memory retrieval: evaluated=%d candidates, passed_threshold=%d (threshold=%.2f)",
            len(rows),
            len(ranked_memories),
            similarity_threshold,
        )

        if getattr(settings, "DEBUG_LOG_RAW_CONTENT", False):
            # Opt-in debug only — disabled by default
            for item in debug_memories:
                logger.debug(
                    "[OPT-IN DEBUG] Memory id=%s type=%s sim=%.4f score=%.4f: %s",
                    item["id"],
                    item["memory_type"],
                    item["similarity"],
                    item["retrieval_score"],
                    item["content"],
                )
        else:
            for item in debug_memories:
                logger.debug(
                    "Retrieved memory id=%s type=%s sim=%.4f score=%.4f (raw content omitted)",
                    item["id"],
                    item["memory_type"],
                    item["similarity"],
                    item["retrieval_score"],
                )

        return ranked_memories, debug_memories
