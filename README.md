# OpsPilot: AI-Assisted Incident Response Lab

A production-style DevOps/SRE lab that runs on one Ubuntu machine without Kubernetes. It serves a small order system, breaks it on purpose, detects the failure, investigates it with a local AI model and applies a fix only after a human approves.

> This is a personal learning project. The incidents are simulated and the payment service is a mock. The problems in the build log below really happened while building it.

## Contents
1. [Why this project](#why-this-project)
2. [Architecture](#architecture)
3. [Technology and why it was chosen](#technology-and-why-it-was-chosen)
4. [Repository layout](#repository-layout)
5. [Build log, step by step](#build-log-step-by-step)
6. [Incident summary](#incident-summary)
7. [Run it yourself](#run-it-yourself)
8. [Limits and next work](#limits-and-next-work)
9. [Questions this project helps answer](#questions-this-project-helps-answer)

## Why this project
A list of tools does not show that someone can operate a system. Day-to-day DevOps work is a loop: **deploy, observe, alert, investigate, fix, prevent**. This lab was built to practise that whole loop, including the parts that go wrong.

Constraints:
- One Ubuntu 26.04 machine (12 cores, 14 GB RAM, limited disk).
- No Kubernetes, because it is too heavy for this setup.
- Some software development (APIs, tests, migrations), because operating an application means reading and fixing its code.
- An AI component, with strict limits on what it may do.

## Architecture

```mermaid
flowchart LR
  U[Client] --> N[Nginx]
  N -->|active| B["Orders API blue"]
  N -.->|standby| G["Orders API green"]
  B --> DB[(PostgreSQL)]
  B -->|queue order id| R[(Redis)]
  R --> W[Worker]
  W -->|charge| P[Payment mock]
  W -->|update status| DB
```

### Observability

```mermaid
flowchart LR
  APP[Orders API] -->|/metrics| PR[Prometheus]
  PR -->|alert rules| AM[Alertmanager]
  PR --> GF[Grafana]
  C[Container logs] --> AL[Alloy] --> LK[Loki] --> GF
```

### Delivery pipeline

```mermaid
flowchart LR
  P[Push to main] --> T[Lint and tests]
  P --> S[Gitleaks secret scan]
  T --> I[Build images]
  S --> I
  I --> V{Trivy HIGH or CRITICAL?}
  V -->|yes| X[Stop, do not publish]
  V -->|no| GH[Push to GHCR]
```

### Life of an order
1. The client sends `POST /orders` to Nginx on port 8000.
2. The API saves the order as `pending` in PostgreSQL.
3. It pushes the order ID to a Redis list and replies at once.
4. The worker takes the ID and calls the payment mock.
5. The order becomes `paid`, or is retried and finally marked `failed`.

The queue means a slow payment provider does not make the API slow. The work piles up in the queue instead, so queue depth must be monitored.

### Incident flow

```mermaid
sequenceDiagram
  participant P as Prometheus
  participant H as Human
  participant A as Scripts
  participant S as System
  P->>H: Alert is firing
  H->>A: Run investigate.py
  A->>P: Read alerts and metrics
  A->>S: Read logs, status, settings, commits
  A-->>H: Model hypothesis, which may be wrong
  H->>A: Run remediate.py
  A-->>H: One allow-listed action
  H->>A: Type yes
  A->>S: Run the action and write the audit log
```

## Technology and why it was chosen

| Tool | Role here | Why |
| --- | --- | --- |
| FastAPI, SQLAlchemy, pytest | Orders API, payment mock, tests | Small, quick to read, easy to test |
| Alembic | Database migrations | Schema changes are versioned |
| PostgreSQL | Order storage | Common production database |
| Redis | Work queue | Separates the API from slow payment calls |
| Docker, Compose | Run all services | Enough for one machine |
| Nginx | Reverse proxy, blue-green switch | Traffic moves without stopping the API |
| GitHub Actions, GHCR | CI and image registry | Every push is checked |
| Gitleaks, Trivy | Secret and vulnerability scans | Block bad artefacts before release |
| Terraform | Observability volumes | Infrastructure described as code |
| Ansible | Daily database backup | Repeatable machine configuration |
| Prometheus, Alertmanager, Grafana | Metrics, alerts, dashboard | Detect problems |
| Loki, Alloy | Central logs | Search all services in one place |
| Ollama, `qwen2.5:3b` | Local AI model | No API cost, data stays on the machine |

## Repository layout

```
services/orders/    API, worker, migrations, tests, Dockerfile
services/payment/   payment mock with DELAY_SECONDS and FAILURE_RATE
deploy/             Compose files, Nginx config, deploy.sh
infra/              Terraform and Ansible
observability/      Prometheus, alerts, Grafana, Loki, Alloy
runbooks/           what to do for each alert
agent/              investigate.py and remediate.py
docs/evals/         recorded AI answers and audit log
.github/workflows/  CI pipeline
```

## Build log, step by step

Each step was committed and pushed once it worked, so the Git history follows this log.

### Step 0: Repository
Created a public repository with a description, topics and the MIT license, so anyone may reuse the code.

![Repository created](docs/images/01-repo-created.png)

### Step 1: Project structure
**Did:** created the folders and a `.gitignore` covering `.env`, keys, Terraform state and logs.

**Why:** secrets must be kept out of Git from the first commit, because Git history keeps them.

**Problem:** `git clone` failed with `Permission denied (publickey)`.
**Fix:** added this machine's public SSH key to GitHub and checked it with `ssh -T git@github.com`.

![First push](docs/images/02-first-push.png)

### Step 2: Application services
**Did:** wrote the Orders API, the worker, the payment mock, an Alembic migration and the first tests.

**Why:** operations practice needs a real application with a database, a queue and a dependency that can fail.

- `/healthz` says the process is alive.
- `/readyz` says the database and Redis are reachable, so the service can take traffic.
- The payment mock reads `DELAY_SECONDS` and `FAILURE_RATE`, which are used to cause incidents.

### Step 3: Containers
**Did:** wrote Dockerfiles that run as a non-root user, and a Compose file with health checks and a separate one-off migration container.

**Why:** the same image runs everywhere, and services start in the right order.

**Problem:** the build failed with `image already exists`. Three services were building the same image tag at once.
**Fix:** only one service builds it, and the others reuse it.

![Containerise push](docs/images/03-containerise-push.png)

### Step 4: Blue-green deployment
**Did:** ran two copies of the API, `orders-blue` and `orders-green`, behind Nginx. `deploy/deploy.sh` builds the standby colour, runs migrations, starts it, waits for `/readyz` and only then switches traffic.

**Why:** a bad release should never reach users.

**Test:** a release with a wrong Redis address printed `DEPLOY FAILED` and traffic stayed where it was.

**Problem:** `rollback` failed, because the old container was stopped and the script checked it without starting it. A failed build also overwrote the previous image tag.
**Fix:** rollback starts the old colour first, and the previous image is kept and restored.

**Lesson:** a rollback path has to be tested like a deployment. Both colours share one database, so migrations must stay compatible with the old version.

### Step 5: CI pipeline
**Did:** added GitHub Actions jobs for lint and tests, a Gitleaks secret scan, image build, a Trivy scan and publishing to GHCR. Actions are pinned to commit SHAs.

**Why pin:** release tags of the Trivy action were hijacked in March 2026 ([advisory](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23)). A commit SHA cannot be moved.

**Problem 1:** Trivy blocked both images for `CVE-2025-47273` (HIGH) in setuptools 70.3.0.

| Orders image | Payment image |
| --- | --- |
| ![Trivy orders](docs/images/04-trivy-orders-first.png) | ![Trivy payment](docs/images/05-trivy-payment-first.png) |

**First attempt, which did not work:** upgrading setuptools. The image then had a new setuptools, yet Trivy still reported 70.3.0.

| Orders image | Payment image |
| --- | --- |
| ![Trivy orders again](docs/images/06-trivy-orders-again.png) | ![Trivy payment again](docs/images/07-trivy-payment-again.png) |

**Fix:** removed pip from the runtime images, which the running app does not need. The inferred cause was a copy bundled with pip. The images were scanned locally with Trivy before pushing again.

**Problem 2:** the orders image passed the scan, but the registry push returned `denied`.

![GHCR denied](docs/images/08-ghcr-denied.png)
![CI failed summary](docs/images/09-ci-failed-summary.png)

**Fix:** re-running the failed job succeeded. The exact cause was not identified.

![CI green](docs/images/10-ci-green.png)

### Step 6: Infrastructure as code
**Did:** Terraform created Docker volumes for the observability data. Ansible installed a backup script and a daily cron job that keeps seven days of dumps.

**Why:** setup by hand cannot be repeated or reviewed.

**Checks:** `terraform plan` reported no changes after apply. The second Ansible run reported `changed=0` (idempotent). A manual backup was written. Restoring from it has not been tested yet.

### Step 7: Metrics and logs
**Did:** added `http_requests_total`, `http_request_duration_seconds` and `orders_queue_depth` to the API, then Prometheus and a Grafana dashboard (request rate, p95 latency, queue depth).

![Grafana metrics](docs/images/11-grafana-metrics.png)

Then added Loki and Alloy for central logs, and stopped Redis to see a failure: the API answered `queue unavailable` and recovered after Redis started again.

![Loki errors](docs/images/12-loki-errors.png)

**Real bug found:** the logs showed errors that started *before* Redis was stopped.

![Worker errors](docs/images/13-loki-worker-error.png)

**Cause:** redis-py 8 has a default socket timeout of 5 seconds, and the worker also blocked on the queue for 5 seconds. Every idle wait ended in an error.
**Fix:** block for 2 seconds with a 5 second socket timeout. After redeploying, the count of these errors was 0.

![Worker fix](docs/images/14-worker-fix.png)

**Lesson:** orders were still being paid, so the system looked fine. Working is not the same as healthy.

### Step 8: Alerts and runbooks

| Alert | Condition (held for 1 minute) | Runbook |
| --- | --- | --- |
| `HighErrorRate` | more than 5% of order requests return 5xx | `runbooks/high-error-rate.md` |
| `QueueBacklog` | queue depth above 20 | `runbooks/queue-backlog.md` |
| `RedisUnreachable` | the API cannot read the queue depth | `runbooks/redis-unreachable.md` |

**Test:** a 2 second payment delay and a burst of orders made `QueueBacklog` go to Pending with 96 orders waiting.

![Alert pending](docs/images/15-alert-pending.png)

**Problem:** alerts reacted slowly because rules were evaluated once a minute.
**Fix:** `evaluation_interval: 10s`. Detection time depends on the scrape interval, the evaluation interval and the rule's `for` duration.

### Step 9: AI investigator
**Did:** `agent/investigate.py` collects alerts, metrics, recent error logs, container status, payment settings, recent commits and the matching runbook. A local model then suggests a cause. It only reads.

**Why read-only:** log text is untrusted input, and a small model can be wrong.

**Result: it was wrong both times.**

| Run | Real cause | What the model said |
| --- | --- | --- |
| [1](docs/evals/queue-backlog-run1-wrong.md) | 2 s payment delay, one worker | Claimed delay and failure rate were both 2 |
| [2](docs/evals/queue-backlog-run2-wrong.md) | 2 s payment delay, one worker | Blamed `Connection refused` lines from the payment restart |

Naming the settings and describing the system in the prompt improved the input, but not the answer.

### Step 10: Lost orders
**Problem:** the database showed 22 `failed` orders and 1 `queue_failed`. The `Connection refused` lines pointed to the cause of the failures: the worker retried immediately, so a short payment restart used up every attempt.

**Fix:** 5 attempts with waits of 2, 4, 8 and 16 seconds, covered by a unit test. The stuck orders were set back to `pending` and queued again.

**Proof:** payment was restarted during a burst of 100 orders. The result was 872 `paid` and no other status.

**Trade-offs:** the worker pauses while it waits. A real payment provider would also need an idempotency key before any charge is retried.

### Step 11: Human-approved remediation
**Did:** `agent/remediate.py` maps each alert to one fixed action.

| Alert | Allowed action |
| --- | --- |
| `QueueBacklog` | run 3 workers |
| `RedisUnreachable` | start Redis |
| `HighErrorRate` | roll back |

Nothing runs unless the person types `yes`, and the decision is written to an audit log ([sample](docs/evals/remediation-audit.jsonl)). The code chooses the action, not the model.

**Result:** with about 250 orders queued, approving three workers made the queue drain visibly faster. The payment delay was removed afterwards. Only the `QueueBacklog` action was exercised against the live system.

![Queue drain](docs/images/16-queue-drain.png)

## Incident summary

| Symptom | Root cause | Fix | Prevention |
| --- | --- | --- | --- |
| Rollback stopped with "not ready" | Old container not running | Start it before the check | Test rollback |
| CI would not publish | HIGH CVE in the image | Remove pip | Scan gate in CI |
| Constant worker errors | Equal timeouts | Shorter blocking wait | Read logs even when things look fine |
| Orders marked failed | Immediate retries | Exponential backoff | Unit test and restart test |
| Late alerts | 1 minute evaluation | 10 seconds | Know the alert timing chain |
| Wrong AI diagnosis | Small model, noisy logs | Action allow-list and approval | Record and score answers |

## Run it yourself

Needs Linux, Git, Docker with Compose, Python 3 with `venv`, and a few GB of free disk.

```bash
git clone https://github.com/sonujha78/opspilot-incident-lab.git
cd opspilot-incident-lab
cp deploy/.env.example deploy/.env        # change both passwords before starting
for v in prometheus grafana loki tempo; do docker volume create opspilot_$v; done
./deploy/deploy.sh
./deploy/deploy.sh                        # second run starts the other colour
docker compose -f deploy/compose.yaml up -d prometheus alertmanager grafana loki alloy
curl localhost:8000/readyz
```

| Service | Address |
| --- | --- |
| API | http://localhost:8000 |
| Grafana (user `admin`) | http://localhost:3000 |
| Prometheus alerts | http://localhost:9090/alerts |
| Alertmanager | http://localhost:9093 |

Create an order:
```bash
curl -X POST localhost:8000/orders -H 'Content-Type: application/json' -d '{"item":"book","amount":500}'
curl localhost:8000/orders/1
```

Cause the queue incident, investigate and fix:
```bash
docker run -d --name ollama -p 127.0.0.1:11434:11434 -v ollama:/root/.ollama ollama/ollama:0.40.20
docker exec ollama ollama pull qwen2.5:3b

DELAY_SECONDS=2 docker compose -f deploy/compose.yaml up -d --no-deps payment
sleep 5
for i in $(seq 250); do
  curl -s -o /dev/null -X POST localhost:8000/orders -H 'Content-Type: application/json' -d '{"item":"book","amount":500}'
done
sleep 75
python3 agent/investigate.py
python3 agent/remediate.py
```

Restore normal settings:
```bash
docker compose -f deploy/compose.yaml up -d --no-deps payment
docker compose -f deploy/compose.yaml up -d --no-deps --scale worker=1 worker
```

Run the tests:
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
(cd services/orders && ../../.venv/bin/python -m pytest -q)
(cd services/payment && ../../.venv/bin/python -m pytest -q)
```

## Limits and next work
- The AI part is a fixed evidence-collection script plus a model, not an autonomous agent.
- Alertmanager sends no notifications yet.
- Images published to GHCR are not yet used by the deploy script, which builds locally.
- Not done: distributed tracing (Tempo), k6 load tests, encrypted secrets (SOPS), memory, disk, certificate and data-loss incidents, and a restore test.
- Alloy reads the Docker socket and Loki runs as root. Both are lab shortcuts, not production settings.

## Questions this project helps answer
- **How do you deploy without downtime?** Blue-green behind Nginx with a readiness check before the switch.
- **Liveness or readiness?** Alive process versus able to serve with its dependencies.
- **A scan blocks a release. What do you do?** Find which package copy is flagged, fix or remove it, scan again.
- **Why a queue?** It keeps the API fast when payment is slow, at the cost of delayed completion.
- **How do you stop retries losing work?** Back off, limit attempts, make the operation idempotent and keep a way to requeue.
- **Would you let AI fix production?** Not on its own. Limit actions in code, require approval, keep an audit trail and measure how often it is wrong.

## License
[MIT](LICENSE)
