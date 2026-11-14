import json
import logging

import redis

from app.core.config import settings

logger = logging.getLogger("bookit.redis")
_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
    return _client


def cache_get_json(key: str):
    try:
        raw = get_redis().get(key)
        return json.loads(raw) if raw else None
    except redis.RedisError:
        return None


def cache_set_json(key: str, value, ttl: int = 30) -> None:
    try:
        get_redis().setex(key, ttl, json.dumps(value))
    except redis.RedisError:
        logger.warning("cache set failed for %s", key)


def cache_delete_pattern(pattern: str) -> None:
    try:
        r = get_redis()
        for key in r.scan_iter(match=pattern):
            r.delete(key)
    except redis.RedisError:
        logger.warning("cache delete failed for %s", pattern)


def publish_event(channel: str, payload: dict) -> None:
    try:
        get_redis().publish(channel, json.dumps(payload))
    except redis.RedisError:
        logger.warning("publish failed on %s", channel)
