# Investigation

Model: qwen2.5:3b

Probable cause: The payment service is experiencing connection issues, indicated by the worker logs showing "Errno 111" Connection refused errors. This suggests the payment service is not responding as expected, causing the worker to fail and not process orders.

Evidence: 
- Logs showing "Errno 111" Connection refused errors.
- High queue depth (118) indicating orders are piling up.
- No data for error_ratio, suggesting the error rate is high.

Suggested next step: Check the payment service logs and metrics to confirm if it is slow or failing. Verify the DELAY_SECONDS and FAILURE_RATE settings.

Confidence: Medium

If the payment service is confirmed to be slow or failing, the next step would be to adjust the DELAY_SECONDS and FAILURE_RATE settings in the runbook. If the payment service is confirmed to be working correctly, then the issue may be with the worker or other factors not directly related to the payment service.

## Evidence

```json
{
  "alerts": [
    {
      "name": "QueueBacklog",
      "state": "firing",
      "summary": "Orders are piling up in the queue"
    }
  ],
  "metrics": {
    "queue_depth": "118",
    "error_ratio": "no data",
    "p95_latency_seconds": "0.009646739130434782"
  },
  "containers": "alertmanager: Up 55 minutes\nalloy: Up 4 hours\ngrafana: Up 4 hours\nloki: Up 9 minutes\nmigrate: Exited (0) 5 hours ago\nnginx: Up 5 hours\norders-blue: Up 4 hours\norders-green: Up 4 hours\npayment: Up About a minute\npostgres: Up 5 hours (healthy)\nprometheus: Up 49 minutes\nredis: Up 4 hours (healthy)\nworker: Up 4 hours",
  "payment_settings": {
    "DELAY_SECONDS": "2",
    "FAILURE_RATE": "0"
  },
  "recent_commits": "54442e7 47 minutes ago fix: evaluate alert rules every 10 seconds\nc0f8c73 52 minutes ago feat: add alerting and runbooks\n97951db 4 hours ago fix: stop worker timing out on idle Redis queue\n01977f1 4 hours ago feat: add centralised logging with Loki and Alloy\naf6cc1c 4 hours ago feat: add metrics and Grafana dashboard",
  "error_logs": [
    "worker: 2026-12-29 10:45:45,161 WARNING worker payment failed order_id=549 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:45,172 WARNING worker payment failed order_id=550 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:45,182 WARNING worker payment failed order_id=551 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:45,193 WARNING worker payment failed order_id=552 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:45,202 WARNING worker payment failed order_id=553 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:45,213 WARNING worker payment failed order_id=554 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:45,224 WARNING worker payment failed order_id=555 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:45,234 WARNING worker payment failed order_id=556 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:45,248 WARNING worker payment failed order_id=557 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,278 WARNING worker payment failed order_id=558 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,288 WARNING worker payment failed order_id=559 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,296 WARNING worker payment failed order_id=560 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,305 WARNING worker payment failed order_id=561 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,314 WARNING worker payment failed order_id=562 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,324 WARNING worker payment failed order_id=563 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,333 WARNING worker payment failed order_id=564 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,342 WARNING worker payment failed order_id=565 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,352 WARNING worker payment failed order_id=566 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,362 WARNING worker payment failed order_id=567 attempt=1 error=[Errno 111] Connection refused",
    "worker: 2026-12-29 10:45:46,371 WARNING worker payment failed order_id=568 attempt=1 error=[Errno 111] Connection refused"
  ],
  "runbooks": {
    "QueueBacklog": "# Queue backlog\n1. Is the worker running? docker compose -f deploy/compose.yaml ps worker\n2. Worker logs: docker compose -f deploy/compose.yaml logs --tail 50 worker\n3. Is the payment service slow or failing? Check DELAY_SECONDS and FAILURE_RATE.\n4. Add workers: docker compose -f deploy/compose.yaml up -d --no-deps --scale worker=3 worker\n"
  }
}
```
