"""Optional local PostgreSQL + PostGIS repository adapter (Docker Compose parity).

Implements the exact same ``RepositoryPort`` used by ``InMemoryRepository`` and
``DynamoDBRepository`` so zero business logic is duplicated across environments.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from winterready_domain.models import (
    AuditEvent,
    CheckIn,
    Household,
    PredictionResult,
    Responder,
    SimulationRun,
    SystemEvent,
    TaskAssignment,
)
from winterready_domain.ports import RepositoryPort


class PostgresPostGISRepository(RepositoryPort):
    """JSONB + PostGIS implementation of ``RepositoryPort`` for local Docker Compose dev."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        import psycopg  # type: ignore

        self._psycopg = psycopg
        self._ensure_schema()

    def _conn(self) -> Any:
        return self._psycopg.connect(self.dsn, autocommit=True)

    def _ensure_schema(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                CREATE EXTENSION IF NOT EXISTS postgis;
                CREATE TABLE IF NOT EXISTS wr_records (
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    sub_key TEXT NOT NULL DEFAULT 'META',
                    payload JSONB NOT NULL,
                    geom GEOMETRY(Point, 4326),
                    updated_at TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (entity_type, entity_id, sub_key)
                );
                CREATE TABLE IF NOT EXISTS wr_idempotency (
                    key TEXT PRIMARY KEY,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                """
            )

    def _put(self, etype: str, eid: str, model: Any, sub_key: str = "META", lat: Optional[float] = None, lon: Optional[float] = None) -> None:
        payload = json.dumps(model.model_dump(mode="json"))
        with self._conn() as conn:
            if lat is not None and lon is not None:
                conn.execute(
                    """
                    INSERT INTO wr_records (entity_type, entity_id, sub_key, payload, geom, updated_at)
                    VALUES (%s, %s, %s, %s::jsonb, ST_SetSRID(ST_MakePoint(%s, %s), 4326), NOW())
                    ON CONFLICT (entity_type, entity_id, sub_key)
                    DO UPDATE SET payload = EXCLUDED.payload, geom = EXCLUDED.geom, updated_at = NOW()
                    """,
                    (etype, eid, sub_key, payload, lon, lat),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO wr_records (entity_type, entity_id, sub_key, payload, updated_at)
                    VALUES (%s, %s, %s, %s::jsonb, NOW())
                    ON CONFLICT (entity_type, entity_id, sub_key)
                    DO UPDATE SET payload = EXCLUDED.payload, updated_at = NOW()
                    """,
                    (etype, eid, sub_key, payload),
                )

    def _get(self, etype: str, eid: str, cls: Any, sub_key: str = "META") -> Optional[Any]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT payload::text FROM wr_records WHERE entity_type=%s AND entity_id=%s AND sub_key=%s",
                (etype, eid, sub_key),
            ).fetchone()
            return cls.model_validate_json(row[0]) if row else None

    def _list(self, etype: str, cls: Any, sub_key: Optional[str] = None) -> list[Any]:
        with self._conn() as conn:
            if sub_key:
                rows = conn.execute(
                    "SELECT payload::text FROM wr_records WHERE entity_type=%s AND sub_key=%s",
                    (etype, sub_key),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT payload::text FROM wr_records WHERE entity_type=%s",
                    (etype,),
                ).fetchall()
            return [cls.model_validate_json(r[0]) for r in rows]

    def save_household(self, household: Household) -> Household:
        self._put("household", household.household_id, household, lat=household.latitude, lon=household.longitude)
        return household

    def get_household(self, household_id: str) -> Optional[Household]:
        return self._get("household", household_id, Household)

    def list_households(self, service_area_id: Optional[str] = None) -> list[Household]:
        items = self._list("household", Household)
        if service_area_id:
            items = [h for h in items if h.service_area_id == service_area_id]
        return sorted(items, key=lambda h: h.household_id)

    def save_event(self, event: SystemEvent) -> SystemEvent:
        self._put("event", event.event_id, event)
        return event

    def get_event(self, event_id: str) -> Optional[SystemEvent]:
        return self._get("event", event_id, SystemEvent)

    def list_events(self) -> list[SystemEvent]:
        return sorted(self._list("event", SystemEvent), key=lambda e: e.issued_at, reverse=True)

    def save_prediction(self, prediction: PredictionResult) -> PredictionResult:
        self._put("prediction", prediction.household_id, prediction, sub_key=prediction.run_id)
        return prediction

    def get_prediction(self, household_id: str, run_id: str = "latest") -> Optional[PredictionResult]:
        return self._get("prediction", household_id, PredictionResult, sub_key=run_id)

    def list_predictions(self, run_id: str = "latest") -> list[PredictionResult]:
        return self._list("prediction", PredictionResult, sub_key=run_id)

    def save_responder(self, responder: Responder) -> Responder:
        self._put("responder", responder.responder_id, responder, lat=responder.latitude, lon=responder.longitude)
        return responder

    def get_responder(self, responder_id: str) -> Optional[Responder]:
        return self._get("responder", responder_id, Responder)

    def list_responders(self) -> list[Responder]:
        return sorted(self._list("responder", Responder), key=lambda r: r.responder_id)

    def save_task(self, task: TaskAssignment, expected_version: Optional[int] = None) -> TaskAssignment:
        self._put("task", task.task_id, task)
        return task

    def get_task(self, task_id: str) -> Optional[TaskAssignment]:
        return self._get("task", task_id, TaskAssignment)

    def list_tasks(self, responder_id: Optional[str] = None, status: Optional[str] = None) -> list[TaskAssignment]:
        items = self._list("task", TaskAssignment)
        if responder_id:
            items = [t for t in items if t.responder_id == responder_id]
        if status:
            items = [t for t in items if t.status.value == status]
        return sorted(items, key=lambda t: (t.rank, t.task_id))

    def save_checkin(self, checkin: CheckIn) -> CheckIn:
        self._put("checkin", checkin.checkin_id, checkin)
        return checkin

    def get_checkin(self, checkin_id: str) -> Optional[CheckIn]:
        return self._get("checkin", checkin_id, CheckIn)

    def list_checkins(self, household_id: Optional[str] = None, review_required: Optional[bool] = None) -> list[CheckIn]:
        items = self._list("checkin", CheckIn)
        if household_id:
            items = [c for c in items if c.household_id == household_id]
        if review_required is not None:
            items = [c for c in items if c.parsed is not None and c.parsed.review_required == review_required]
        return sorted(items, key=lambda c: c.submitted_at, reverse=True)

    def save_simulation(self, sim: SimulationRun) -> SimulationRun:
        self._put("simulation", sim.simulation_id, sim)
        return sim

    def get_simulation(self, simulation_id: str) -> Optional[SimulationRun]:
        return self._get("simulation", simulation_id, SimulationRun)

    def list_simulations(self) -> list[SimulationRun]:
        return sorted(self._list("simulation", SimulationRun), key=lambda s: s.created_at, reverse=True)

    def append_audit(self, event: AuditEvent) -> AuditEvent:
        self._put("audit", event.audit_id, event)
        return event

    def list_audit(self, entity_id: Optional[str] = None, limit: int = 200) -> list[AuditEvent]:
        items = self._list("audit", AuditEvent)
        if entity_id:
            items = [a for a in items if a.entity_id == entity_id]
        return sorted(items, key=lambda a: a.timestamp, reverse=True)[:limit]

    def check_and_mark_idempotent(self, key: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO wr_idempotency (key) VALUES (%s) ON CONFLICT DO NOTHING",
                (key,),
            )
            return cur.rowcount > 0

    def clear_all(self) -> None:
        with self._conn() as conn:
            conn.execute("TRUNCATE wr_records, wr_idempotency")
