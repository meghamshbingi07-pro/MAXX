import json
import logging
import re
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


async def generate_response(messages: list[dict]) -> str:
    ollama_url = f"{settings.OLLAMA_BASE_URL}/api/chat"
    payload = {
        "model": settings.OLLAMA_CHAT_MODEL,
        "messages": messages,
        "stream": False,
    }

    timeout = httpx.Timeout(
        connect=30.0,
        read=300.0,
        write=30.0,
        pool=30.0,
    )

    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            ollama_url,
            json=payload,
        )

    response.raise_for_status()
    data = response.json()
    content = data.get("message", {}).get("content", "")

    logger.info(
        "LLM chat completion received: status=%s, response_length=%d",
        response.status_code,
        len(content),
    )

    if getattr(settings, "DEBUG_LOG_RAW_CONTENT", False):
        logger.debug("[OPT-IN DEBUG] LLM raw response: %s", content)

    return content


async def generate_json_response(messages: list[dict]):
    ollama_url = f"{settings.OLLAMA_BASE_URL}/api/chat"
    payload = {
        "model": settings.OLLAMA_CHAT_MODEL,
        "messages": messages,
        "stream": False,
    }

    timeout = httpx.Timeout(
        connect=30.0,
        read=300.0,
        write=30.0,
        pool=30.0,
    )

    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            ollama_url,
            json=payload,
        )

    response.raise_for_status()
    data = response.json()
    content = data.get("message", {}).get("content", "")

    logger.info(
        "LLM JSON completion received: status=%s, response_length=%d",
        response.status_code,
        len(content),
    )

    if getattr(settings, "DEBUG_LOG_RAW_CONTENT", False):
        logger.debug("[OPT-IN DEBUG] LLM JSON raw response: %s", content)

    # Try to extract a JSON array from the assistant content using a regex
    match = re.search(r"\[[\s\S]*\]", content)
    if not match:
        logger.warning("No JSON array pattern found in LLM extraction response.")
        return []

    try:
        return json.loads(match.group())
    except json.JSONDecodeError as e:
        logger.warning("Failed to decode extracted JSON: %s", e)
        return []
