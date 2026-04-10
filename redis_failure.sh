echo "DEMO: Redis Failure via Wrong Password"
echo "=========================================="
echo ""

# Step 1: Show current health
echo "STEP 1: Health BEFORE failure"
curl -s http://localhost:8080/health | python3 -m json.tool
echo ""

# Step 2: Update .env with wrong password and restart
echo "STEP 2: Changing Redis password to simulate outage..."
cp .env .env.backup

# Temporarily modify .env with wrong password
sed -i '' 's/REDIS_PASSWORD=.*/REDIS_PASSWORD=WRONG_PASSWORD_123/' .env

# RECREATE containers
docker compose up -d --force-recreate gateway-1 gateway-2 gateway-3
sleep 8

echo "  Gateways recreated with wrong Redis password!"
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
mv .env.backup .env
docker compose up -d --force-recreate gateway-1 gateway-2 gateway-3
sleep 8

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