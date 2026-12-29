# High error rate
1. Check the dashboard: which status codes, and since when?
2. Search Loki: {service=~"orders-.*"} |= "ERROR"
3. Was there a recent deploy? If yes: ./deploy/deploy.sh rollback
4. Otherwise check Redis and PostgreSQL: docker compose -f deploy/compose.yaml ps
