from __future__ import annotations

import hashlib
import json
from typing import Any

from redis import Redis

from app.core.config import settings


def get_redis_connection() -> Redis:
    print(f"[redis] connecting to {settings.redis_url}")
    return Redis.from_url(settings.redis_url, decode_responses=False)


def get_text_redis_connection() -> Redis:
    return Redis.from_url(settings.redis_url, decode_responses=True)


def normalize_query(query: str) -> str:
    return " ".join(query.strip().lower().split())


def cache_key_for_query(query: str) -> str:
    digest = hashlib.md5(normalize_query(query).encode("utf-8")).hexdigest()
    return f"memo-cache:{digest}"


def get_cached_result(query: str) -> dict[str, Any] | None:
    data = get_text_redis_connection().get(cache_key_for_query(query))
    return json.loads(data) if data else None


def set_cached_result(query: str, payload: dict[str, Any]) -> None:
    get_text_redis_connection().setex(
        cache_key_for_query(query),
        settings.cache_ttl_seconds,
        json.dumps(payload),
    )
