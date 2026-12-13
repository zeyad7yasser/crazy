import json
from typing import Any

from redis.asyncio import Redis

from app.config import settings


memory_fallback: dict[str, str] = {}
redis_client = Redis.from_url(settings.redis_url, decode_responses=True)


async def set_json(key: str, value: Any, ttl_seconds: int | None = None) -> None:
    payload = json.dumps(value, ensure_ascii=False)
    try:
        await redis_client.set(key, payload, ex=ttl_seconds)
    except Exception:
        memory_fallback[key] = payload


async def get_json(key: str, default: Any = None) -> Any:
    payload = None
    try:
        payload = await redis_client.get(key)
    except Exception:
        payload = memory_fallback.get(key)
    if payload is None:
        return default
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return default


async def delete_key(key: str) -> None:
    try:
        await redis_client.delete(key)
    except Exception:
        memory_fallback.pop(key, None)
