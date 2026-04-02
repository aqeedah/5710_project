# gateway/app/redis_client.py
import redis
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class RedisClient:
    """Manages Redis connection for distributed rate limiting"""
    
    def __init__(self):
        self.client = None
        self._connect()
    
    def _connect(self):
        """Initialize Redis connection using environment variables"""
        try:
            self.client = redis.Redis(
                host=os.getenv('REDIS_HOST', 'localhost'),
                port=int(os.getenv('REDIS_PORT', 6379)),
                password=os.getenv('REDIS_PASSWORD', None),
                ssl=os.getenv('REDIS_SSL', 'false').lower() == 'true',
                socket_timeout=float(os.getenv('REDIS_TIMEOUT', 2.0)),
                socket_connect_timeout=float(os.getenv('REDIS_CONNECT_TIMEOUT', 2.0)),
                decode_responses=True,  # Automatically decode bytes to strings
                retry_on_timeout=True,   # Retry on timeout errors
                health_check_interval=30  # Check connection every 30 seconds
            )
            # Test connection
            self.client.ping()
            logger.info("Connected to Redis Cloud successfully")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.client = None
    
    def is_connected(self) -> bool:
        """Check if Redis connection is active"""
        if not self.client:
            return False
        try:
            return self.client.ping()
        except:
            return False
    
    def get_client(self) -> Optional[redis.Redis]:
        """Return Redis client or None if not connected"""
        return self.client

# Singleton instance
redis_client_instance = RedisClient()