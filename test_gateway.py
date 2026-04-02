# test_gateway.py - Simple working gateway
from fastapi import FastAPI
import uvicorn

app = FastAPI()

@app.get("/")
async def root():
    return {"message": "API Gateway is working!", "status": "success"}

@app.get("/health")
async def health():
    return {"status": "healthy", "python_version": "3.12"}

if __name__ == "__main__":
    print("Starting API Gateway...")
    uvicorn.run(app, host="127.0.0.1", port=8000)