# gateway/app/auth.py
from jose import JWTError, jwt
from fastapi import HTTPException, Request
import os

SECRET_KEY = os.getenv("JWT_SECRET", "dev-secret-key-change-this")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

async def verify_jwt(request: Request) -> dict:
    """Extract and validate JWT token from Authorization header"""
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")
    
    token = auth_header.split(" ")[1]
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        request.state.user_id = payload.get("sub")
        request.state.tier = payload.get("tier", "free")
        return {"user_id": request.state.user_id, "tier": request.state.tier}
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")