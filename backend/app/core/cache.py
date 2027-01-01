"""Redis caching with graceful fallback."""

import json
import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

_redis = None
_redis_available = False


async def _get_redis():
    """Lazy-initialize Redis connection."""
    global _redis, _redis_available

    if _redis is not None:
        return _redis

    from app.core.config import settings

    if not settings.redis_url:
        _redis_available = False
        return None

    try:
        import redis.asyncio as aioredis

        _redis = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=2,
        )
        await _redis.ping()
        _redis_available = True
        logger.info("Redis connected at %s", settings.redis_url)
        return _redis
    except Exception as e:
        logger.warning("Redis unavailable: %s — running without cache", e)
        _redis_available = False
        _redis = None
        return None


async def cache_get(key: str) -> Optional[Any]:
    """Get value from cache."""
    r = await _get_redis()
    if r is None:
        return None
    try:
        val = await r.get(f"smartscrape:{key}")
        return json.loads(val) if val else None
    except Exception as e:
        logger.debug("Cache get error: %s", e)
        return None


async def cache_set(key: str, value: Any, ttl: int = 3600) -> bool:
    """Set value in cache with TTL."""
    r = await _get_redis()
    if r is None:
        return False
    try:
        await r.set(f"smartscrape:{key}", json.dumps(value), ex=ttl)
        return True
    except Exception as e:
        logger.debug("Cache set error: %s", e)
        return False


async def cache_delete(key: str) -> bool:
    """Delete value from cache."""
    r = await _get_redis()
    if r is None:
        return False
    try:
        await r.delete(f"smartscrape:{key}")
        return True
    except Exception as e:
        logger.debug("Cache delete error: %s", e)
        return False


async def cache_close():
    """Close Redis connection."""
    global _redis, _redis_available
    if _redis is not None:
        try:
            await _redis.close()
        except Exception:
            pass
        _redis = None
        _redis_available = False
