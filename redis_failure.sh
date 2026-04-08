echo "DEMO: Redis Failure via Wrong Password"
echo "=========================================="
echo ""

# Step 1: Show current health
echo "STEP 1: Health BEFORE failure"
curl -s http://localhost:8080/health | python3 -m json.tool
echo ""

# Step 2: Update docker-compose with wrong password and restart
echo "STEP 2: Changing Redis password to simulate outage..."
cd /Users/simoni/projects/5710_project

# Temporarily modify docker-compose with wrong password
sed -i.bak 's/\(REDIS_URL=rediss:\/\/default:\)[^@]*\(@.*\)/\1WRONG_PASSWORD\2/' docker-compose.yml

# Restart gateways
docker compose restart gateway-1 gateway-2 gateway-3
sleep 5

echo "  Gateways restarted with wrong Redis password!"
echo ""

# Step 3: Check health during failure
echo "STEP 3: Health DURING failure"
curl -s http://localhost:8080/health | python3 -m json.tool
echo ""

# Step 4: Send requests - should use memory fallback
echo "STEP 4: Sending requests during Redis outage"
python3 test_client.py --username fail_test --tier free --requests 10 --delay 0.1
echo ""

# Step 5: Restore correct password
echo "STEP 5: Restoring correct Redis password..."
mv dockercompose.yml.bak docker-compose.yml
docker compose restart gateway-1 gateway-2 gateway-3
sleep 5

# Step 6: Wait for circuit breaker
echo "STEP 6: Waiting for circuit breaker to close (30 seconds)..."
for i in {30..1}; do
    echo -ne "   Waiting $i seconds...\r"
    sleep 1
done
echo ""

# Step 7: Verify recovery
echo "STEP 7: Health AFTER recovery"
curl -s http://localhost:8080/health | python3 -m json.tool
echo ""

echo "DEMO COMPLETE!"