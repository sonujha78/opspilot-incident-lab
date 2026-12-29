# Queue backlog
1. Is the worker running? docker compose -f deploy/compose.yaml ps worker
2. Worker logs: docker compose -f deploy/compose.yaml logs --tail 50 worker
3. Is the payment service slow or failing? Check DELAY_SECONDS and FAILURE_RATE.
4. Add workers: docker compose -f deploy/compose.yaml up -d --no-deps --scale worker=3 worker
