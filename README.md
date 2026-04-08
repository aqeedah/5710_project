# Distributed API Gateway with Global Rate Limiting

## Team: Group 8
## Course: ENGR 5710G Network Computing (Winter 2026)

## Team Members

| Name | Student ID |
|------|------------|
| Shakil Ahamed Hridoy | 100980969 |
| Simoni Mehul Solanki | 101002735 |
| Akidabanu Mohmmadazam Laliwala | 101004402 |

## Project Overview

This project implements a **distributed API gateway** that enforces **global rate limiting** across multiple gateway instances. The system demonstrates key distributed systems concepts including:

- **Distributed State Management** – Redis-based centralized counters
- **Concurrency** – FastAPI async/await handling thousands of connections
- **Resilience** – Circuit breaker pattern with automatic fallback
- **Security** – JWT authentication with tier-based authorization
- **Observability** – Prometheus metrics and structured logging

## Features

### Core Features
- **3 Gateway Instances** – Horizontal scaling demonstration
- **Global Rate Limiting** – Free tier: 10 req/min, Premium tier: 100 req/min
- **JWT Authentication** – Bearer token with tier claims
- **Load Balancing** – Nginx round-robin with health checks

### Resilience Features
- **Circuit Breaker** – Opens after 3 failures, half-open after 30s
- **Memory Fallback** – Degraded operation when Redis unavailable
- **Timeout Handling** – 2-second timeout for backend calls
- **Gateway Failover** – Automatic traffic redistribution on instance failure

### Observability
- **Prometheus Metrics** – Request count, latency, rate limit hits
- **Health Checks** – `/health` endpoint for load balancer
- **Correlation IDs** – Request tracing across all services
- **Structured Logging** – JSON format logs

## Prerequisites

| Requirement | Version | Installation |
|-------------|---------|--------------|
| Docker Desktop | 4.20+ | [docker.com](https://docker.com) |
| Python | 3.11+ | [python.org](https://python.org) |
| Redis Cloud Account | Free Tier | [upstash.com](https://upstash.com) |

## Quick Start

### 1. Clone Project
```bash
git clone https://github.com/aqeedah/5710_project
cd 5710_project
```

### 2. Configure Redis Cloud (free tier)
```bash
# Sign up at https://upstash.com
# Create database → Copy connection string
```
### 3. Set up environment
```bash
cp .env.example .env
# Edit .env with your Redis Cloud URL
```

### 4. Build and run

```bash
# Build all containers
docker-compose build --no-cache

# Start the system
docker-compose up -d

# Verify all containers are running
docker-compose ps
```

### 5. Test System

```bash
# Run the complete test suite
python3 test_client.py --all
```

## Testing Commands

```bash
# Check system health
python3 test_client.py --health

# Test free tier rate limiting (10 req/min)
python3 test_client.py --username test --tier free --requests 15

# Test premium tier (100 req/min)
python3 test_client.py --premium

# Test distributed rate limiting across 3 gateways
python3 test_client.py --distributed

# Test slow backend timeout handling
python3 test_client.py --slow

# Run all tests
python3 test_client.py --all
```

## Manual API Testing

```bash
# Get JWT token
curl -X POST http://localhost:8080/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username":"demo","tier":"free"}'

# Call protected endpoint (replace TOKEN with actual token)
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:8080/api/users/123

# Check health
curl http://localhost:8080/health

# View Prometheus metrics
curl http://localhost:8080/metrics
```

## Failure Scenarios

### Scenario 1: Gateway Instance Crash
```bash
# Start continuous requests
python3 test_client.py --username crash_test --tier free --requests 100 --delay 0.05 &

# Kill one gateway
docker stop gateway-1

# Observe requests continue via gateway-2 and gateway-3
# Check Nginx failover logs
docker logs nginx-lb --tail 10

# Restart failed gateway
docker start gateway-1
```

### Scenario 2: Redis Failure (Local Redis)

```bash
# Check health before failure
curl http://localhost:8080/health

# Stop Redis (simulates cloud outage)
docker stop redis-local

# Check health shows degraded
curl http://localhost:8080/health

# Requests still work (memory fallback)
python3 test_client.py --username fallback_test --requests 5

# Restore Redis
docker start redis-local

# Automatic recovery after 30 seconds
sleep 30
curl http://localhost:8080/health
```

### Scenario 2b: Redis Failure (Upstash Cloud)

```bash
# Run failure with wrong password demo script
./redis_failure.sh
```

### Scenario 3: Slow Backend Timeout

```bash
# Get token
TOKEN=$(curl -s -X POST http://localhost:8080/auth/token -H "Content-Type: application/json" -d '{"username":"test","tier":"free"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Test with 5-second delay (triggers 504 timeout)
curl "http://localhost:8080/api/slow?delay=5" -H "Authorization: Bearer $TOKEN"
# Expected: 504 Gateway Timeout after 2 seconds
```

## License
This project was developed for academic purposes as part of ENGR 5710G – Network Computing at Ontario Tech University.

## Acknowledgments
- Professor Dr. Qusay H. Mahmoud for course guidance
- ENGR 5710G course materials for distributed systems concepts
- FastAPI, Redis, and Docker communities for excellent documentation
