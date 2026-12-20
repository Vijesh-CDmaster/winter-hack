# WinterReady — System Architecture

WinterReady separates **Hearthline** (predictive winter risk physics & uncertainty), **Relay** (human-supervised coordination & verification), and **Cloud Infrastructure** through clean Python ports and adapters.

## Logical Layers

```
┌──────────────────────────────────────────────────────────────────────┐
│  apps/web (Next.js App Router, Tailwind, MapLibre GL, Responder PWA) │
│   Coordinator | Strategy Compare | Unresolved | Resident | Responder │
└────────────────────────────────┬─────────────────────────────────────┘
                                 │ HTTPS JSON (/api/v1) + JWT / Demo Role
┌────────────────────────────────▼─────────────────────────────────────┐
│  Transport: FastAPI (local dev/demo)  |  API GW HTTP API + Lambda    │
│             (apps/api/main.py)        |  (apps/api/lambda_handlers/) │
└────────────────────────────────┬─────────────────────────────────────┘
                                 │ Shared Application Services
┌────────────────────────────────▼─────────────────────────────────────┐
│  packages/domain           packages/simulation                       │
│  - Pydantic v2 models      - Thermal cooling model (Newtonian)       │
│  - Safety invariants       - Battery runtime calculator              │
│  - Consent & RBAC checks   - Unit-safe hazard time & slack           │
│  - Check-in rule parser    - Seeded Monte Carlo (P10/P50/P90)        │
│  - Audit event envelope    - OR-Tools CP-SAT scheduler + baselines   │
│  - Repository ports        - 300-household deterministic generator   │
└────────────────────────────────┬─────────────────────────────────────┘
                                 │ Adapter Ports
┌────────────────────────────────▼─────────────────────────────────────┐
│  packages/cloud-adapters                                             │
│  - InMemoryRepository (instant zero-dep tests & local demo)          │
│  - DynamoDBRepository (Provisioned <=25 RCU/25 WCU single-table)     │
│  - PostgresPostGISRepository (local Docker Compose parity)           │
│  - S3StorageAdapter / LocalStorageAdapter                            │
│  - SNSEventBus / LocalEventBus                                       │
└──────────────────────────────────────────────────────────────────────┘
```

## AWS Event Flows

1. **Synchronous API:** CloudFront/Pages → API Gateway HTTP API → Cognito JWT Authorizer → Lambda → DynamoDB (Provisioned) / S3 Presigned URL.
2. **Async Risk/Simulation Jobs:** API Lambda → SQS (`wr-prediction-jobs`, `wr-simulation-jobs`) + DLQ → Worker Lambda → DynamoDB → SNS (`wr-system-events`).
3. **Human-Supervised Workflow:** API Lambda → Step Functions Standard (`storm-response-workflow`) → Store Event → Predict → Schedule (`status=recommended`) → Notify Coordinator → **`waitForTaskToken` pause (max 24h)** → Human Coordinator JWT calls `/scheduler/approve` → `SendTaskSuccess` → Atomic DynamoDB `TransactWriteItems` (Task + Responder + Audit).
4. **Observability:** Structured JSON logs with `correlation_id` → CloudWatch Logs (7-day retention) + alarms inside Always Free caps.
5. **No Autonomous Dispatch:** Every state machine path, API route, and UI button blocks transitioning `recommended -> approved` without an explicit human coordinator/admin JWT and recorded reason.
