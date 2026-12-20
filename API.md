# WinterReady — API Contract (`/api/v1`)

All endpoints return JSON. Errors follow a consistent envelope:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable description",
    "correlation_id": "req-uuid",
    "details": {}
  }
}
```

## Endpoints

- **Households:** `POST /households`, `GET /households`, `GET /households/{id}`, `PATCH /households/{id}`, `POST /households/{id}/consent`
- **Events:** `POST /events`, `GET /events`, `GET /events/{id}`, `POST /events/simulate`
- **Predictions:** `POST /predictions/thermal`, `POST /predictions/battery`, `POST /predictions/uncertainty`, `POST /predictions/recompute`
- **Scheduler:** `POST /scheduler/run`, `GET /scheduler/queue`, `GET /scheduler/explain/{id}`, `POST /scheduler/override`, `POST /scheduler/approve`
- **Check-ins:** `POST /check-ins`, `GET /check-ins`, `POST /check-ins/parse`, `POST /check-ins/review`
- **Responders & Tasks:** `GET /responders`, `GET /responders/{id}/tasks`, `POST /tasks/{id}/accept`, `POST /tasks/{id}/reject`, `POST /tasks/{id}/arrive`, `POST /tasks/{id}/complete`
- **Simulations:** `POST /simulations`, `POST /simulations/{id}/run`, `GET /simulations/{id}`, `POST /simulations/{id}/compare`, `POST /simulations/{id}/replay`
- **Audit & Demo Controls:** `GET /audit`, `POST /demo/reset`, `GET /health`

## Role-Based Headers (Local Demo Mode)

In AWS, API Gateway validates **Cognito JWT** (`cognito:groups`). Locally, the API accepts `X-Demo-Role` (`resident` | `responder` | `coordinator` | `admin`) and `X-Demo-Actor` for rapid testing of RBAC rules. Approval/override endpoints strictly reject `resident`, `responder`, and unauthenticated calls (`403 Forbidden`).
