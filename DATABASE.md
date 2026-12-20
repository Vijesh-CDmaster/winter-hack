# WinterReady — Database Design

## 1. AWS Cloud Database: Amazon DynamoDB (`winterready-main`)

**Capacity mode:** **Provisioned** (NOT On-Demand, to stay inside the Always Free 25 RCU / 25 WCU account pool).
- Base table: `10 RCU / 10 WCU`
- `GSI1` (`AREA` / `STATUS` / `DATASET` / `QUEUE` lookups): `10 RCU / 10 WCU`
- `GSI2` (`RESP#<id>#TASKS` / `CHECKIN#REVIEW`): `5 RCU / 5 WCU`
- **Total pooled capacity:** `25 RCU / 25 WCU` (`\$0.00` Always Free). PITR & continuous backups disabled by default.

| Entity | PK | SK | GSI1PK / GSI1SK | GSI2PK / GSI2SK | TTL |
|---|---|---|---|---|---|
| Household | `HH#<id>` | `PROFILE` | `AREA#<area>#HH` / `<id>` | — | None |
| Consent | `HH#<id>` | `CONSENT#<ts>#<id>` | `DATASET#synthetic` / `<ts>` | — | None |
| Device | `HH#<id>` | `DEVICE#<id>` | — | — | None |
| Reading | `HH#<id>` | `READING#<ts>` | — | — | 90d |
| Event | `EVENT#<id>` | `META` | `EVENT#ALL` / `<ts>` | — | None |
| Prediction | `HH#<id>` | `PRED#<run>#<ts>` | `RUN#<run>` / `<risk>#<slack>` | — | 30d |
| Check-in | `HH#<id>` | `CHECKIN#<ts>#<id>` | `CHECKIN#ALL` / `<ts>` | `CHECKIN#REVIEW#<flag>` / `<ts>` | None |
| Responder | `RESP#<id>` | `PROFILE` | `AREA#<area>#RESP` / `<id>` | — | None |
| Task | `TASK#<id>` | `META` | `TASK#<status>` / `<slack>#<id>` | `RESP#<resp_id>#TASKS` / `<status>#<ts>` | None |
| Simulation | `SIM#<id>` | `META` / `RESULT#<strategy>` | `SIM#ALL` / `<ts>` | — | 30d |
| Audit Event | `AUDIT#<entity>` | `TS#<ts>#<id>` | `AUDIT#ALL` / `<ts>` | — | None |
| Idempotency | `IDEM#<key>` | `LOCK` | — | — | 24h |

**Rules:** No table scans in application paths. Conditional writes on `TASK#<id>/META` (`version = :v`). `TransactWriteItems` on approval (Task + Responder capacity + Audit record).

## 2. Local Development Database: PostgreSQL + PostGIS (Optional Docker Compose)

Defined in `infrastructure/local/docker-compose.yml` + `infrastructure/local/init.sql` mirroring all core tables (`households`, `consents`, `devices`, `readings`, `events`, `risk_clocks`, `responders`, `tasks`, `resources`, `messages`, `referrals`, `audit_logs`) with PostGIS geometry columns. The zero-dependency `InMemoryRepository` is enabled by default for instant local testing and demos.
