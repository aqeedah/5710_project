# gateway/app/main.py
from fastapi import FastAPI, Depends, HTTPException, Request
import os
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import your modules
from .auth import verify_jwt
from .rate_limiter import RateLimiter

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize app
app = FastAPI(title="Distributed API Gateway")

# Initialize rate limiter
rate_limiter = RateLimiter()

@app.get("/")
async def root():
    return {"message": "API Gateway is running!", "status": "healthy"}

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "redis_connected": rate_limiter.redis_client is not None
    }

@app.get("/api/users/{user_id}")
async def get_user(
    user_id: str,
    request: Request,
    auth_data: dict = Depends(verify_jwt)
):
    """Protected endpoint with rate limiting"""
    user_id_from_token = auth_data["user_id"]
    tier = auth_data["tier"]
    
    # Set limit based on tier
    limit = "100/minute" if tier == "premium" else "10/minute"
    
    # Check rate limit
    allowed = await rate_limiter.check_rate_limit(
        key=f"rate_limit:{user_id_from_token}",
        limit=limit
    )
    
    if not allowed:
        raise HTTPException(
            status_code=429,
            headers={"Retry-After": "60"},
            detail=f"Rate limit exceeded. Limit: {limit}"
        )
    
    return {
        "user_id": user_id_from_token,
        "tier": tier,
        "message": f"Request successful for user {user_id}",
        "limit": limit
    }