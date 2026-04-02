# gateway/app/rate_limiter.py
import redis
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class RateLimiter:
    def __init__(self):
        self.redis_client = None
        self._connect_redis()
    
    def _connect_redis(self):
        """Connect to Redis (cloud or local)"""
        try:
            self.redis_client = redis.Redis(
                host=os.getenv('REDIS_HOST', 'localhost'),
                port=int(os.getenv('REDIS_PORT', 6379)),
                password=os.getenv('REDIS_PASSWORD', None),
                ssl=os.getenv('REDIS_SSL', 'false').lower() == 'true',
                socket_timeout=2.0,
                decode_responses=True
            )
            self.redis_client.ping()
            logger.info("Connected to Redis successfully")
        except Exception as e:
            logger.warning(f"Could not connect to Redis: {e}")
            self.redis_client = None
    
    async def check_rate_limit(self, key: str, limit: str) -> bool:
        """Check if request is within rate limit"""
        if not self.redis_client:
            # No Redis - allow request (degraded mode)
            logger.warning(f"Redis unavailable, allowing request for {key}")
            return True
        
        try:
            # Parse limit (e.g., "10/minute")
            count, period = limit.split('/')
            count = int(count)
            
            # Get current count
            current = self.redis_client.get(key)
            if current is None:
                # First request in window
                self.redis_client.setex(key, 60, 1)  # 60 seconds for minute
                return True
            
            current = int(current)
            if current >= count:
                logger.info(f"Rate limit exceeded for {key}: {current}/{count}")
                return False
            
            # Increment counter
            self.redis_client.incr(key)
            return True
            
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            return True  # Fail open