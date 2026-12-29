# Redis unreachable
1. docker compose -f deploy/compose.yaml ps redis
2. docker compose -f deploy/compose.yaml logs --tail 50 redis
3. Start it: docker compose -f deploy/compose.yaml start redis
4. Confirm: curl localhost:8000/readyz, then look for orders with status queue_failed.
