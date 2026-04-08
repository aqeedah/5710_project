"""Mock Backend Service"""

import time
import os
from fastapi import FastAPI, HTTPException

app = FastAPI()
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"

# Mock data
USERS = {
    "1": {"id": "1", "name": "Alice", "email": "alice@example.com"},
    "2": {"id": "2", "name": "Bob", "email": "bob@example.com"},
    "123": {"id": "123", "name": "Test User", "email": "test@example.com"},
}

PRODUCTS = {
    "1": {"id": "1", "name": "Laptop", "price": 999.99},
    "2": {"id": "2", "name": "Mouse", "price": 29.99},
}

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.get("/api/users/{user_id}")
async def get_user(user_id: str):
    if user_id not in USERS:
        raise HTTPException(404, f"User {user_id} not found")
    return USERS[user_id]

@app.get("/api/products/{product_id}")
async def get_product(product_id: str):
    if product_id not in PRODUCTS:
        raise HTTPException(404, f"Product {product_id} not found")
    return PRODUCTS[product_id]

@app.get("/api/slow")
async def slow_endpoint(delay: float = 5.0):
    """Deliberately slow endpoint for timeout testing"""
    if not DEMO_MODE:
        return {"message": "Demo mode disabled"}
    time.sleep(min(delay, 10))
    return {"status": "completed", "delay_seconds": delay}

@app.get("/")
async def root():
    return {"service": "Mock Backend", "endpoints": ["/api/users", "/api/products", "/api/slow"]}