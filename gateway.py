# gateway.py - Complete API Gateway with Rate Limiting
from fastapi import FastAPI, HTTPException, Request
from datetime import datetime
import time
import uvicorn
from contextlib import asynccontextmanager

# Simple in-memory rate limiter (will replace with Redis later)
rate_limits = {}

def check_rate_limit(identifier: str, limit: int, window_seconds: int = 60):
    """Check if request is within rate limit"""
    now = time.time()
    
    if identifier not in rate_limits:
        rate_limits[identifier] = []
    
    # Clean old entries
    rate_limits[identifier] = [
        req_time for req_time in rate_limits[identifier] 
        if now - req_time < window_seconds
    ]
    
    if len(rate_limits[identifier]) >= limit:
        remaining = window_seconds - (now - rate_limits[identifier][0])
        return False, max(1, int(remaining))
    
    rate_limits[identifier].append(now)
    remaining = limit - len(rate_limits[identifier])
    return True, remaining

# Simple JWT-like token verification (simplified for demo)
def verify_token(token: str):
    """Simple token verification - replace with real JWT later"""
    # For demo: token should be "user_<name>_tier_<tier>"
    try:
        parts = token.split('_')
        if len(parts) >= 4 and parts[0] == 'user':
            user_id = parts[1]
            tier = parts[3] if len(parts) > 3 else 'free'
            return {"user_id": user_id, "tier": tier}
    except:
        pass
    return None

app = FastAPI(
    title="Distributed API Gateway",
    description="API Gateway with Rate Limiting",
    version="1.0.0"
)

@app.on_event("startup")
async def startup_event():
    print("=" * 50)
    print("API Gateway Starting...")
    print("=" * 50)
    print("Endpoints:")
    print("  GET  /                - Root endpoint")
    print("  GET  /health          - Health check")
    print("  GET  /api/public      - Public endpoint (no auth)")
    print("  GET  /api/private     - Private endpoint (needs token)")
    print("  GET  /api/premium     - Premium endpoint (higher rate limit)")
    print("=" * 50)

@app.get("/")
async def root():
    return {
        "message": "Distributed API Gateway",
        "status": "running",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "rate_limits_stored": len(rate_limits),
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/public")
async def public_endpoint(request: Request):
    """Public endpoint with rate limiting"""
    client_ip = request.client.host
    allowed, remaining = check_rate_limit(client_ip, limit=10, window_seconds=60)
    
    if not allowed:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": str(remaining)},
            detail=f"Rate limit exceeded. Try again in {remaining} seconds."
        )
    
    return {
        "message": "Public data accessed",
        "your_ip": client_ip,
        "rate_limit_remaining": remaining,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/private")
async def private_endpoint(request: Request):
    """Private endpoint - requires auth token"""
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid token")
    
    token = auth_header.split(" ")[1]
    user_info = verify_token(token)
    
    if not user_info:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    client_ip = request.client.host
    identifier = f"{user_info['user_id']}:{client_ip}"
    
    # Different limits based on tier
    limit = 50 if user_info['tier'] == 'premium' else 20
    allowed, remaining = check_rate_limit(identifier, limit=limit, window_seconds=60)
    
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded for {user_info['tier']} tier"
        )
    
    return {
        "message": f"Welcome {user_info['user_id']}!",
        "tier": user_info['tier'],
        "rate_limit_remaining": remaining,
        "data": "This is protected information",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/premium")
async def premium_endpoint(request: Request):
    """Premium endpoint - higher rate limits"""
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing token")
    
    token = auth_header.split(" ")[1]
    user_info = verify_token(token)
    
    if not user_info or user_info['tier'] != 'premium':
        raise HTTPException(status_code=403, detail="Premium tier required")
    
    identifier = user_info['user_id']
    # Premium users get 100 requests per minute
    allowed, remaining = check_rate_limit(identifier, limit=100, window_seconds=60)
    
    if not allowed:
        raise HTTPException(status_code=429, detail="Premium rate limit exceeded")
    
    return {
        "message": f"Premium content for {user_info['user_id']}",
        "rate_limit_remaining": remaining,
        "premium_data": "This is exclusive premium content",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/metrics")
async def metrics():
    """Simple metrics endpoint"""
    return {
        "total_rate_limits": len(rate_limits),
        "active_identifiers": list(rate_limits.keys())[:10],  # Show first 10
        "timestamp": datetime.now().isoformat()
    }

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🚀 DISTRIBUTED API GATEWAY WITH RATE LIMITING")
    print("=" * 60)
    print("\n📋 TESTING INSTRUCTIONS:")
    print("-" * 40)
    print("1. Public endpoint (no auth):")
    print("   curl http://localhost:8000/api/public")
    print("\n2. Private endpoint (free tier):")
    print("   curl -H 'Authorization: Bearer user_test_tier_free' http://localhost:8000/api/private")
    print("\n3. Private endpoint (premium tier):")
    print("   curl -H 'Authorization: Bearer user_test_tier_premium' http://localhost:8000/api/private")
    print("\n4. Premium endpoint (premium only):")
    print("   curl -H 'Authorization: Bearer user_test_tier_premium' http://localhost:8000/api/premium")
    print("\n5. Test rate limiting (send 11 requests quickly):")
    print("   for i in {1..11}; do curl -s http://localhost:8000/api/public; done")
    print("=" * 60)
    print("\n✨ Gateway starting on http://localhost:8000\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)