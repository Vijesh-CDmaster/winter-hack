# WinterReady — Testing Strategy & Commands

## 1. Python Unit & Integration Tests (`pytest`)
```powershell
python -m pytest tests/unit tests/integration -v
```
Covers:
- Thermal cooling equation & all edge cases (`ALREADY_BELOW_THRESHOLD`, `UNREACHABLE_UNDER_MODEL`, `HEATING_ACTIVE`, `INSUFFICIENT_DATA`)
- Battery runtime estimator & `Unknown` field propagation
- Comparable hazard time & P10 slack calculation
- Seeded Monte Carlo reproducibility (identical seed ⇒ identical P10/P50/P90)
- Google OR-Tools solver constraints (capacity, availability, no duplicates, urgency weighting)
- 3-strategy comparator dynamic metrics (FCFS vs Static Vulnerability vs Dynamic Slack)
- Deterministic check-in parser & human-review flagging
- API `/api/v1` contract, RBAC (`403` on non-coordinator approval), consent enforcement, audit log integrity, idempotency

## 2. Frontend Typecheck, Unit & Build
```powershell
cd apps/web
pnpm typecheck
pnpm build
```

## 3. Infrastructure Validation (No AWS Credentials Required)
```powershell
cd infrastructure/aws
terraform init -backend=false
terraform validate
```

## 4. End-to-End Demo Verification (`tests/e2e/`)
Playwright spec walking through the 9-step deterministic demo against local API + Next.js UI.
