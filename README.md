# WinterReady

**Intelligent Winter Safety Platform — Predictive Risk (Hearthline) & Human-Supervised Coordination (Relay)**

> **Simulation & Prototype Notice:** WinterReady is a hackathon prototype and simulation platform. It is **not** a real emergency response system, medical device, or clinical decision-making tool. All household records, temperatures, battery specs, outages, and outcomes in this repository are **synthetic and clearly labeled as simulated**. Human approval is mandatory before any responder assignment is issued.

## Architecture Overview

WinterReady uses **Option A: AWS-Native Serverless Core + Shared Python Engines + Local FastAPI Adapter**:

- **Hearthline (`packages/simulation`)**: Deterministic thermal cooling model, battery runtime estimator, unit-safe hazard-time calculator, seeded Monte Carlo P10/P50/P90 uncertainty engine, and Google OR-Tools slack-based scheduler (with FCFS & Static Vulnerability baselines).
- **Shared Domain (`packages/domain`)**: Pydantic v2 models, explicit unknown-data representation, safety invariants, consent enforcement, deterministic check-in message parser, audit event schemas, and repository port interfaces.
- **Cloud Adapters (`packages/cloud-adapters`)**: Zero-duplication adapters implementing repository/event/storage ports for **AWS DynamoDB (Provisioned)**, **In-Memory / JSON-Snapshot (zero-dep local demo)**, and **PostgreSQL + PostGIS (Docker Compose local dev)**.
- **Backend API (`apps/api`)**: FastAPI `/api/v1` for local development & instant hackathon demos, plus thin AWS Lambda handlers (`apps/api/lambda_handlers/`) reusing the exact same service layer.
- **Frontend (`apps/web`)**: Next.js App Router + React + TypeScript + Tailwind CSS with icy-blue light/dark design system, color-blind-safe risk scale, MapLibre GL outage heatmap, soft SVG illustrations, Coordinator 3-pane dashboard, Strategy Comparison view, Resident registration & check-in flow, Unresolved Cases tab, Simulation Control Panel, and mobile-first Responder PWA with IndexedDB offline cache & service worker.
- **Infrastructure (`infrastructure/aws`)**: Terraform (AWS-native serverless: Cognito Essentials/Lite, API Gateway HTTP API, Lambda with X-Ray tracing, DynamoDB Provisioned ≤25 RCU/WCU + Streams, S3 private SSE-S3, SQS + DLQs, SNS email/fanout, EventBridge Scheduler hourly recalculation, Step Functions Standard with `waitForTaskToken` human approval, CloudWatch 7-day logs + 6 alarms + ops dashboard, CloudTrail trail, SSM Standard, IAM Access Analyzer, AWS Budgets, Cost Anomaly Detection; optional CloudFront, custom EventBridge bus, IoT Core, ECR).

## Quick Start (Local Demo — Zero AWS Cost)

### 1. Backend API & Simulation Engine (Python)

```powershell
python -m pip install -e packages/domain -e packages/simulation -e packages/cloud-adapters -e apps/api
python -m pytest tests/unit tests/integration
python -m uvicorn winterready_api.main:app --reload --port 8000
```

### 2. Frontend Web & Responder PWA (Next.js)

```powershell
cd apps/web
pnpm install
pnpm dev
```

Open `http://localhost:3000`:
- `/` — Landing & role switcher (with gentle ambient falling snow)
- `/coordinator` — 3-pane Coordinator Dashboard (MapLibre heatmap, ranked queue, "Why this household?" drawer)
- `/compare` — 3-lane Strategy Comparison (Call-Order vs Static Vulnerability vs Dynamic Slack)
- `/unresolved` — Dedicated Unresolved Cases tab (silence is never safety)
- `/resident` — Mobile-first Resident registration & check-in flow (large-text toggle, amber check-in CTAs)
- `/responder` — Mobile-first Responder PWA (single task card, Directions, Arrived / Assisted / Unable, IndexedDB offline sync)
- `/simulation` — 9-Step Deterministic Demo & Simulation Control Panel
- `/audit` — Immutable Audit Log & Event History

## Safety Guardrails

1. No autonomous emergency dispatch — human approval is enforced in API, UI, and Step Functions (`waitForTaskToken`).
2. Silence / missing check-ins are always displayed as **`Unknown`**, never safe.
3. Missing device/thermal parameters remain **`null` / `Unknown`**, never guessed defaults.
4. Every prediction displays assumptions, model version, uncertainty range (`P10`–`P90`), and placeholder-threshold notice.
5. No claims of lives saved, illnesses prevented, or clinical accuracy.
6. No real emergency numbers, no paid SMS, no Bedrock/paid AI APIs.

## Key Documents

- [ASSUMPTIONS.md](ASSUMPTIONS.md) — Model, data, and architecture defaults
- [ARCHITECTURE.md](ARCHITECTURE.md) — System & event-flow architecture
- [AWS_FREE_TIER_MATRIX.md](AWS_FREE_TIER_MATRIX.md) — Service-by-service Free Tier classification & cost table
- [DATABASE.md](DATABASE.md) — DynamoDB single-table & local Postgres/PostGIS schema
- [API.md](API.md) — `/api/v1` REST API contract
- [SECURITY.md](SECURITY.md) — RBAC, consent, IAM, safety invariants
- [DEPLOYMENT.md](DEPLOYMENT.md) — Terraform deployment & teardown guide
- [TESTING.md](TESTING.md) — Test suites & verification matrix
- [DEMO_GUIDE.md](DEMO_GUIDE.md) — 9-step deterministic judge walkthrough
