import redis
from fastapi import HTTPException, Request

from app.core.redis_client import get_redis


def rate_limit(limit: int, window_seconds: int = 60):
    """Fixed-window limiter keyed by route and client IP. Fails open if Redis is down."""

    def dependency(request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        key = f"rl:{request.url.path}:{ip}"
        try:
            r = get_redis()
            count = r.incr(key)
            if count == 1:
                r.expire(key, window_seconds)
            if count > limit:
                raise HTTPException(status_code=429, detail="Too many requests, slow down")
        except redis.RedisError:
            return

    return dependency
