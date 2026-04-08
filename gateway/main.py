import os
import uuid
import time
import json
from datetime import datetime, timedelta
from contextlib import asynccontextmanager

import redis.asyncio as redis
import httpx
from fastapi import FastAPI, HTTPException, Request, Depends, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from prometheus_client import Counter, Histogram, Gauge, generate_latest
from jose import jwt, JWTError
from pydantic import BaseModel

# ========== CONFIGURATION ==========
REDIS_HOST = os.getenv("REDIS_HOST", "redis-local")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")
REDIS_SSL = os.getenv("REDIS_SSL", "false").lower() == "true"

if REDIS_PASSWORD:
    REDIS_URL = f"rediss://default:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}" if REDIS_SSL else f"redis://default:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}"
else:
    REDIS_URL = f"rediss://{REDIS_HOST}:{REDIS_PORT}" if REDIS_SSL else f"redis://{REDIS_HOST}:{REDIS_PORT}"

JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret")
FREE_LIMIT = int(os.getenv("FREE_TIER_LIMIT", "10").split('/')[0])
PREMIUM_LIMIT = int(os.getenv("PREMIUM_TIER_LIMIT", "100").split('/')[0])
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"
INSTANCE_ID = os.getenv("INSTANCE_ID", "gateway-unknown")
BACKEND_URL = "http://backend:8000"

# ========== PROMETHEUS METRICS ==========
requests_total = Counter('gateway_requests_total', 'Total requests', ['method', 'endpoint', 'status', 'instance'])
request_duration = Histogram('gateway_request_duration_seconds', 'Request duration', ['method', 'endpoint', 'instance'])
rate_limit_hits = Counter('gateway_rate_limit_hits_total', 'Rate limit rejections', ['user_tier', 'instance'])
redis_status = Gauge('gateway_redis_connection_status', 'Redis status', ['instance'])
circuit_breaker_state = Gauge('gateway_circuit_breaker_state', 'Circuit breaker state', ['instance'])

# ========== CIRCUIT BREAKER ==========
class CircuitBreaker:
    def __init__(self):
        self.state = "CLOSED"
        self.failure_count = 0
        self.last_failure_time = None
        self.threshold = 3
        self.timeout = 30
    
    def record_success(self):
        if self.state == "HALF_OPEN":
            self.state = "CLOSED"
            circuit_breaker_state.labels(instance=INSTANCE_ID).set(0)
        self.failure_count = 0
    
    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.state == "CLOSED" and self.failure_count >= self.threshold:
            self.state = "OPEN"
            circuit_breaker_state.labels(instance=INSTANCE_ID).set(1)
    
    def allow_request(self) -> bool:
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN":
            if time.time() - self.last_failure_time >= self.timeout:
                self.state = "HALF_OPEN"
                circuit_breaker_state.labels(instance=INSTANCE_ID).set(2)
                return True
            return False
        return True

circuit_breaker = CircuitBreaker()

# ========== RATE LIMITER (Built-in) ==========
class DistributedRateLimiter:
    def __init__(self):
        self.redis_client = None
        self.fallback_mode = False
        self.memory_counters = {}
        self.memory_expiry = {}
    
    def set_redis_client(self, client):
        self.redis_client = client
    
    async def check(self, key: str, user_tier: str) -> bool:
        limit = PREMIUM_LIMIT if user_tier == "premium" else FREE_LIMIT
        full_key = f"rate_limit:{key}"
        
        # Try Redis first
        if self.redis_client and not self.fallback_mode:
            try:
                # Atomic increment with expiry using Lua script
                lua_script = """
                local current = redis.call('INCR', KEYS[1])
                if current == 1 then
                    redis.call('EXPIRE', KEYS[1], ARGV[1])
                end
                return current
                """
                current = await self.redis_client.eval(lua_script, 1, full_key, 60)
                return current <= limit
            except Exception as e:
                print(f"Redis error, falling back to memory: {e}")
                self.fallback_mode = True
                circuit_breaker.record_failure()
        
        # Memory fallback
        if not circuit_breaker.allow_request():
            return False
        
        # Clean expired memory entries
        now = time.time()
        to_delete = [k for k, exp in self.memory_expiry.items() if exp < now]
        for k in to_delete:
            del self.memory_counters[k]
            del self.memory_expiry[k]
        
        # Increment counter
        current = self.memory_counters.get(full_key, 0) + 1
        self.memory_counters[full_key] = current
        if current == 1:
            self.memory_expiry[full_key] = now + 60
        
        return current <= limit

rate_limiter = DistributedRateLimiter()

# ========== REDIS CONNECTION ==========
redis_client = None

async def init_redis():
    global redis_client
    try:
        print(f"Connecting to Redis: {REDIS_URL[:50]}...")
        
        redis_client = redis.from_url(
            REDIS_URL,
            socket_timeout=5.0,
            socket_connect_timeout=5.0,
            decode_responses=True
        )
        
        # Test connection
        await redis_client.ping()
        print(f"Redis connected successfully!")
        redis_status.labels(instance=INSTANCE_ID).set(1)
        rate_limiter.set_redis_client(redis_client)
        
    except Exception as e:
        print(f"Redis connection failed: {e}")
        print(f"Using memory-only rate limiting (degraded mode)")
        redis_status.labels(instance=INSTANCE_ID).set(0)

# ========== FASTAPI APP ==========
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_redis()
    yield
    if redis_client:
        await redis_client.close()

app = FastAPI(lifespan=lifespan)
security = HTTPBearer()
http_client = httpx.AsyncClient(timeout=2.0)

# ========== MIDDLEWARE ==========
@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    correlation_id = str(uuid.uuid4())[:8]
    start = time.time()
    response = await call_next(request)
    duration = (time.time() - start) * 1000
    response.headers["X-Correlation-ID"] = f"{INSTANCE_ID}-{correlation_id}"
    return response

@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration = time.time() - start
    request_duration.labels(method=request.method, endpoint=request.url.path, instance=INSTANCE_ID).observe(duration)
    requests_total.labels(method=request.method, endpoint=request.url.path, status=response.status_code, instance=INSTANCE_ID).inc()
    return response

# ========== AUTHENTICATION ==========
class TokenRequest(BaseModel):
    username: str
    tier: str = "free"

@app.post("/auth/token")
async def generate_token(request: TokenRequest):
    token = jwt.encode({
        "sub": request.username,
        "tier": request.tier,
        "exp": datetime.utcnow() + timedelta(hours=1)
    }, JWT_SECRET, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}

async def verify_jwt(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])
        return {"user_id": payload.get("sub"), "tier": payload.get("tier", "free")}
    except JWTError:
        raise HTTPException(401, "Invalid token")

# ========== RATE LIMITING DEPENDENCY ==========
async def check_rate_limit(user_info: dict, endpoint: str):
    user_id = user_info["user_id"]
    tier = user_info["tier"]
    key = f"{user_id}:{endpoint}"
    
    allowed = await rate_limiter.check(key, tier)
    
    if not allowed:
        rate_limit_hits.labels(user_tier=tier, instance=INSTANCE_ID).inc()
        limit = PREMIUM_LIMIT if tier == "premium" else FREE_LIMIT
        raise HTTPException(429, detail=f"Rate limit exceeded: {limit} requests per minute")
    
    return True

# ========== ENDPOINTS ==========
@app.get("/health")
async def health():
    redis_ok = False
    if redis_client:
        try:
            await redis_client.ping()
            redis_ok = True
        except:
            pass
    return {
        "status": "healthy" if redis_ok else "degraded",
        "instance": INSTANCE_ID,
        "redis": "connected" if redis_ok else "disconnected",
        "circuit_breaker": circuit_breaker.state
    }

@app.get("/metrics")
async def metrics():
    return Response(content=generate_latest(), media_type="text/plain")

@app.get("/")
async def root():
    return {
        "service": "Distributed API Gateway",
        "version": "1.0.0",
        "instance": INSTANCE_ID,
        "features": ["JWT Authentication", "Distributed Rate Limiting", "Circuit Breaker"]
    }

@app.get("/api/users/{user_id}")
async def get_user(user_id: str, user_info: dict = Depends(verify_jwt)):
    await check_rate_limit(user_info, "/api/users")
    try:
        resp = await http_client.get(f"{BACKEND_URL}/api/users/{user_id}")
        return resp.json()
    except httpx.TimeoutException:
        raise HTTPException(504, "Backend timeout")
    except Exception as e:
        raise HTTPException(503, f"Backend unavailable: {str(e)}")

@app.get("/api/products/{product_id}")
async def get_product(product_id: str, user_info: dict = Depends(verify_jwt)):
    await check_rate_limit(user_info, "/api/products")
    try:
        resp = await http_client.get(f"{BACKEND_URL}/api/products/{product_id}")
        return resp.json()
    except httpx.TimeoutException:
        raise HTTPException(504, "Backend timeout")
    except Exception as e:
        raise HTTPException(503, f"Backend unavailable: {str(e)}")

@app.get("/api/slow")
async def slow_endpoint(user_info: dict = Depends(verify_jwt), delay: float = 5.0):
    """Demo endpoint for timeout testing"""
    await check_rate_limit(user_info, "/api/slow")
    if not DEMO_MODE:
        return {"message": "Demo mode disabled"}
    try:
        resp = await http_client.get(f"{BACKEND_URL}/api/slow", params={"delay": delay})
        return resp.json()
    except httpx.TimeoutException:
        raise HTTPException(504, f"Backend timeout after {delay}s")