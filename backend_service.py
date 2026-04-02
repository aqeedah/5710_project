# backend_service.py - Simulated backend service
from fastapi import FastAPI
import time
import random

app = FastAPI()

# Simulate different failure modes
failure_mode = "normal"  # normal, slow, crash, timeout

@app.get("/api/data")
async def get_data():
    global failure_mode
    
    # Simulate slow response
    if failure_mode == "slow":
        time.sleep(5)  # 5 second delay
    
    # Simulate random failure
    if failure_mode == "random" and random.random() < 0.3:
        return {"error": "Internal server error"}, 500
    
    return {
        "data": "This is from the backend service",
        "timestamp": time.time(),
        "mode": failure_mode
    }

@app.post("/api/failure/slow")
async def enable_slow_mode():
    global failure_mode
    failure_mode = "slow"
    return {"status": "slow mode enabled", "delay": "5 seconds"}

@app.post("/api/failure/normal")
async def enable_normal_mode():
    global failure_mode
    failure_mode = "normal"
    return {"status": "normal mode restored"}

@app.get("/health")
async def health():
    return {"status": "healthy", "mode": failure_mode}

if __name__ == "__main__":
    import uvicorn
    print("Backend Service Running on http://localhost:9000")
    uvicorn.run(app, host="0.0.0.0", port=9000)