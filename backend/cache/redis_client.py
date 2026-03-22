"""
Redis caching layer for GSoC Matchmaker.
"""
import aioredis
from config import settings

_redis_client = None


async def get_redis_client() -> aioredis.Redis:
    """Get or create Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = await aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
    return _redis_client


async def cache_set(key: str, value: str, ttl: int):
    """Set a value in cache with TTL."""
    redis = await get_redis_client()
    await redis.setex(key, ttl, value)


async def cache_get(key: str) -> str:
    """Get a value from cache."""
    redis = await get_redis_client()
    return await redis.get(key)


async def cache_delete(key: str):
    """Delete a value from cache."""
    redis = await get_redis_client()
    await redis.delete(key)


async def cache_exists(key: str) -> bool:
    """Check if key exists in cache."""
    redis = await get_redis_client()
    return await redis.exists(key)
