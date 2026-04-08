#!/usr/bin/env python3
"""Test client for Distributed API Gateway"""

import requests
import time
import argparse

BASE_URL = "http://localhost:8080"
TOKEN_URL = f"{BASE_URL}/auth/token"
API_URL = f"{BASE_URL}/api/users/123"

def get_token(username, tier="free"):
    try:
        resp = requests.post(
            TOKEN_URL, 
            json={"username": username, "tier": tier},  # Changed from 'data' to 'json'
            timeout=5
        )
        if resp.status_code == 200:
            return resp.json()["access_token"]
        print(f"Token error: {resp.status_code} - {resp.text}")
        return None
    except Exception as e:
        print(f"Connection error: {e}")
        return None

def parse_gateway_from_header(corr_id):
    if corr_id and corr_id != "unknown" and "-" in corr_id:
        parts = corr_id.split("-")
        if len(parts) >= 2:
            return f"{parts[0]}-{parts[1]}"
    return "unknown"

def test_rate_limiting(username, tier, num_requests=15, delay=0.5):
    print(f"\n{'='*50}")
    print(f"Rate Limiting Test: {username} ({tier} tier)")
    print(f"{'='*50}")
    
    token = get_token(username, tier)
    if not token:
        return
    headers = {"Authorization": f"Bearer {token}"}
    
    successes, rate_limited = 0, 0
    gateway_hits = {}
    for i in range(num_requests):
        start = time.time()
        try:
            resp = requests.get(API_URL, headers=headers, timeout=5)
            duration = (time.time() - start) * 1000

            corr_id = resp.headers.get("X-Correlation-ID", "unknown")
            gateway = parse_gateway_from_header(corr_id)
            gateway_hits[gateway] = gateway_hits.get(gateway, 0) + 1

            if resp.status_code == 200:
                successes += 1
                print(f"Req {i+1:2d}: 200 OK ({duration:.0f}ms) → {gateway}")
            elif resp.status_code == 429:
                rate_limited += 1
                print(f"Req {i+1:2d}: 429 RATE LIMITED → {gateway}")
            else:
                print(f"Req {i+1:2d}: {resp.status_code} → {gateway}")
        except Exception as e:
            print(f"Req {i+1:2d}: Error - {e}")
        
        time.sleep(delay)
    
    print(f"\nResults: {successes} success, {rate_limited} rate limited")
    print(f"Gateway distribution: {gateway_hits}")
    expected = 10 if tier == "free" else 100
    if successes <= expected:
        print(f"Rate limiting working! (max {expected}, got {successes})")
    else:
        print(f"Rate limiting failed! (expected ≤{expected}, got {successes})")

def test_distributed():
    print(f"\n{'='*50}")
    print("Distributed Rate Limiting Test")
    print(f"{'='*50}")
    
    token = get_token(f"dist_test_{int(time.time())}", "free")
    if not token:
        return
    headers = {"Authorization": f"Bearer {token}"}
    
    successes, gateway_hits = 0, {}
    for i in range(15):
        try:
            resp = requests.get(API_URL, headers=headers, timeout=5)
            corr_id = resp.headers.get("X-Correlation-ID", "unknown")
            gateway = parse_gateway_from_header(corr_id)
            gateway_hits[gateway] = gateway_hits.get(gateway, 0) + 1
            
            if resp.status_code == 200:
                successes += 1
                print(f"Req {i+1:2d}: SUCCESS → {gateway}")
            elif resp.status_code == 429:
                print(f"Req {i+1:2d}: RATE LIMITED → {gateway}")
            else:
                print(f"Req {i+1:2d}: {resp.status_code} → {gateway}")
        except Exception as e:
            print(f"Req {i+1:2d}: Error - {e}")
    
    print(f"\n Gateway distribution: {gateway_hits}")
    print(f"Total successes: {successes}/15")
    if successes == 10:
        print("DISTRIBUTED RATE LIMITING WORKING!")
    else:
        print(f"Expected 10 successes, got {successes}")

def test_health():
    print(f"\n{'='*50}")
    print("Health Check")
    print(f"{'='*50}")
    try:
        resp = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"Health: {resp.json()}")
    except Exception as e:
        print(f"Health error: {e}")

def test_slow_backend():
    print(f"\n{'='*50}")
    print("Slow Backend Timeout Test")
    print(f"{'='*50}")
    
    token = get_token("timeout_test", "free")
    if not token:
        return
    headers = {"Authorization": f"Bearer {token}"}
    
    for delay in [1, 3, 5]:
        start = time.time()
        try:
            resp = requests.get(f"{BASE_URL}/api/slow", headers=headers, params={"delay": delay}, timeout=10)
            duration = (time.time() - start) * 1000
            if resp.status_code == 200:
                print(f"Delay {delay}s: SUCCESS ({duration:.0f}ms)")
            elif resp.status_code == 504:
                print(f"Delay {delay}s: TIMEOUT (504) after {duration:.0f}ms")
            else:
                print(f"Delay {delay}s: {resp.status_code}")
        except requests.exceptions.Timeout:
            duration = (time.time() - start) * 1000
            print(f"Delay {delay}s: CLIENT TIMEOUT ({duration:.0f}ms)")

def test_premium():
    print(f"\n{'='*50}")
    print("Premium Tier Test")
    print(f"{'='*50}")
    
    token = get_token(f"premium_{int(time.time())}", "premium")
    if not token:
        return
    headers = {"Authorization": f"Bearer {token}"}
    
    successes = 0
    gateway_hits = {}

    for i in range(15):
        try:
            resp = requests.get(API_URL, headers=headers, timeout=5)
            corr_id = resp.headers.get("X-Correlation-ID", "unknown")
            gateway = parse_gateway_from_header(corr_id)
            gateway_hits[gateway] = gateway_hits.get(gateway, 0) + 1

            if resp.status_code == 200:
                successes += 1
                print(f"Req {i+1:2d}: SUCCESS → {gateway}")
            else:
                print(f"Req {i+1:2d}: {resp.status_code} → {gateway}")
        except Exception as e:
            print(f"Req {i+1:2d}: Error - {e}")
    
    print(f"\nGateway distribution: {gateway_hits}")
    if successes == 15:
        print(f"Premium tier working! 15/15 requests succeeded")
    else:
        print(f"Premium tier failed: {successes}/15 succeeded")

def test_gateway_failure_demo():
    """Demonstrate gateway failure and Nginx failover"""
    print(f"\n{'='*50}")
    print("Gateway Failure Demo")
    print(f"{'='*50}")
    print("This test shows what happens when a gateway crashes during active traffic.")
    print("\nNOTE: Run this test while killing a gateway in another terminal:")
    print("  docker stop gateway-1")
    print("\nPress Enter to start sending requests...")
    input()
    
    token = get_token(f"failover_{int(time.time())}", "free")
    if not token:
        return
    headers = {"Authorization": f"Bearer {token}"}
    
    print("\nSending 30 requests (0.1s delay). Try killing a gateway now!\n")
    
    for i in range(30):
        try:
            start = time.time()
            resp = requests.get(API_URL, headers=headers, timeout=5)
            duration = (time.time() - start) * 1000
            corr_id = resp.headers.get("X-Correlation-ID", "unknown")
            gateway = parse_gateway_from_header(corr_id)
            
            if resp.status_code == 200:
                print(f" Req {i+1:2d}: SUCCESS ({duration:.0f}ms) → {gateway}")
            else:
                print(f" Req {i+1:2d}: {resp.status_code} → {gateway}")
        except Exception as e:
            print(f" Req {i+1:2d}: Error - {e}")
        
        time.sleep(0.1)
    
    print("\nDemo complete. Nginx automatically routes around failed gateways!")

def run_all():
    test_health()
    test_rate_limiting("test_free", "free", 15, 0.2)
    test_premium()
    test_distributed()
    test_slow_backend()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", "-u", default="test")
    parser.add_argument("--tier", "-t", choices=["free", "premium"], default="free")
    parser.add_argument("--requests", "-r", type=int, default=15)
    parser.add_argument("--delay", "-d", type=float, default=0.5)
    parser.add_argument("--distributed", action="store_true")
    parser.add_argument("--premium", action="store_true")
    parser.add_argument("--health", action="store_true")
    parser.add_argument("--slow", action="store_true")
    parser.add_argument("--gateway-failure", action="store_true")
    parser.add_argument("--all", action="store_true")
    
    args = parser.parse_args()
    
    if args.all:
        run_all()
    elif args.gateway_failure:
        test_gateway_failure_demo()
    elif args.distributed:
        test_distributed()
    elif args.premium:
        test_premium()
    elif args.health:
        test_health()
    elif args.slow:
        test_slow_backend()
    else:
        test_rate_limiting(args.username, args.tier, args.requests, args.delay)