# gateway_with_backend.py - Gateway that calls backend service
from fastapi import FastAPI, HTTPException, Request
import httpx
import time
from contextlib import asynccontextmanager

# In-memory rate limiter
rate_limits = {}

def check_rate_limit(identifier: str, limit: int, window_seconds: int = 60):
    now = time.time()
    
    if identifier not in rate_limits:
        rate_limits[identifier] = []
    
    rate_limits[identifier] = [t for t in rate_limits[identifier] if now - t < window_seconds]
    
    if len(rate_limits[identifier]) >= limit:
        return False, max(1, int(window_seconds - (now - rate_limits[identifier][0])))
    
    rate_limits[identifier].append(now)
    return True, limit - len(rate_limits[identifier])

# Simple token verification
def verify_token(token: str):
    try:
        parts = token.split('_')
        if len(parts) >= 4 and parts[0] == 'user':
            user_id = parts[1]
            tier = parts[3] if len(parts) > 3 else 'free'
            return {"user_id": user_id, "tier": tier}
    except:
        pass
    return None

app = FastAPI(title="API Gateway with Backend")

# HTTP client for backend calls
client = httpx.AsyncClient(timeout=3.0)  # 3 second timeout

@app.on_event("startup")
async def startup():
    print("=" * 50)
    print("API Gateway Starting...")
    print("Backend URL: http://localhost:9000")
    print("=" * 50)

@app.on_event("shutdown")
async def shutdown():
    await client.aclose()

@app.get("/health")
async def health():
    # Check if backend is healthy
    try:
        backend_response = await client.get("http://localhost:9000/health", timeout=1.0)
        backend_status = "healthy" if backend_response.status_code == 200 else "unhealthy"
    except:
        backend_status = "unavailable"
    
    return {
        "gateway_status": "healthy",
        "backend_status": backend_status,
        "rate_limits_tracked": len(rate_limits)
    }

@app.get("/api/public")
async def public_endpoint(request: Request):
    """Public endpoint that calls backend service"""
    client_ip = request.client.host
    allowed, remaining = check_rate_limit(client_ip, limit=10, window_seconds=60)
    
    if not allowed:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": str(remaining)},
            detail=f"Rate limit exceeded. Try again in {remaining} seconds."
        )
    
    # Call backend service with timeout
    try:
        response = await client.get("http://localhost:9000/api/data", timeout=3.0)
        backend_data = response.json()
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Backend service timeout - please try again"
        )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="Backend service unavailable"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Backend error: {str(e)}"
        )
    
    return {
        "message": "Request successful",
        "data": backend_data,
        "rate_limit_remaining": remaining
    }

@app.get("/api/private")
async def private_endpoint(request: Request):
    """Private endpoint with authentication"""
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing token")
    
    token = auth_header.split(" ")[1]
    user_info = verify_token(token)
    
    if not user_info:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    client_ip = request.client.host
    identifier = f"{user_info['user_id']}:{client_ip}"
    limit = 50 if user_info['tier'] == 'premium' else 20
    allowed, remaining = check_rate_limit(identifier, limit=limit)
    
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Rate limit exceeded for {user_info['tier']} tier")
    
    # Call backend
    try:
        response = await client.get("http://localhost:9000/api/data", timeout=3.0)
        backend_data = response.json()
    except:
        backend_data = {"error": "Backend unavailable", "data": "cached_fallback"}
    
    return {
        "message": f"Welcome {user_info['user_id']}",
        "tier": user_info['tier'],
        "backend_data": backend_data,
        "rate_limit_remaining": remaining
    }

@app.get("/metrics")
async def metrics():
    return {
        "total_rate_limits": len(rate_limits),
        "active_identifiers": list(rate_limits.keys())[:10],
        "timestamp": time.time()
    }

if __name__ == "__main__":
    import uvicorn
    print("🚀 API Gateway with Backend Starting...")
    uvicorn.run(app, host="0.0.0.0", port=8000)