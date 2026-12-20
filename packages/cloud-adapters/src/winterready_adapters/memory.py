"""Zero-dependency In-Memory adapters for unit/integration tests and fast local demos."""

from __future__ import annotations

import threading
from typing import Any, Optional

from winterready_domain.models import (
    AuditEvent,
    CheckIn,
    EventEnvelope,
    Household,
    PredictionResult,
    Responder,
    SimulationRun,
    SystemEvent,
    TaskAssignment,
)
from winterready_domain.ports import EventBusPort, RepositoryPort, StoragePort


class OptimisticConcurrencyError(RuntimeError):
    """Raised when a conditional write version check fails."""


class InMemoryRepository(RepositoryPort):
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.clear_all()

    def clear_all(self) -> None:
        with self._lock:
            self._households: dict[str, Household] = {}
            self._events: dict[str, SystemEvent] = {}
            self._predictions: dict[tuple[str, str], PredictionResult] = {}
            self._responders: dict[str, Responder] = {}
            self._tasks: dict[str, TaskAssignment] = {}
            self._checkins: dict[str, CheckIn] = {}
            self._simulations: dict[str, SimulationRun] = {}
            self._audit: list[AuditEvent] = []
            self._idempotency: set[str] = set()

    def save_household(self, household: Household) -> Household:
        with self._lock:
            self._households[household.household_id] = household.model_copy(deep=True)
            return household

    def get_household(self, household_id: str) -> Optional[Household]:
        with self._lock:
            hh = self._households.get(household_id)
            return hh.model_copy(deep=True) if hh else None

    def list_households(self, service_area_id: Optional[str] = None) -> list[Household]:
        with self._lock:
            items = list(self._households.values())
            if service_area_id:
                items = [h for h in items if h.service_area_id == service_area_id]
            return [h.model_copy(deep=True) for h in sorted(items, key=lambda h: h.household_id)]

    def save_event(self, event: SystemEvent) -> SystemEvent:
        with self._lock:
            self._events[event.event_id] = event.model_copy(deep=True)
            return event

    def get_event(self, event_id: str) -> Optional[SystemEvent]:
        with self._lock:
            evt = self._events.get(event_id)
            return evt.model_copy(deep=True) if evt else None

    def list_events(self) -> list[SystemEvent]:
        with self._lock:
            return [
                e.model_copy(deep=True)
                for e in sorted(self._events.values(), key=lambda e: e.issued_at, reverse=True)
            ]

    def save_prediction(self, prediction: PredictionResult) -> PredictionResult:
        with self._lock:
            self._predictions[(prediction.household_id, prediction.run_id)] = prediction.model_copy(deep=True)
            return prediction

    def get_prediction(self, household_id: str, run_id: str = "latest") -> Optional[PredictionResult]:
        with self._lock:
            p = self._predictions.get((household_id, run_id))
            return p.model_copy(deep=True) if p else None

    def list_predictions(self, run_id: str = "latest") -> list[PredictionResult]:
        with self._lock:
            return [
                p.model_copy(deep=True)
                for (_, r_id), p in self._predictions.items()
                if r_id == run_id
            ]

    def save_responder(self, responder: Responder) -> Responder:
        with self._lock:
            self._responders[responder.responder_id] = responder.model_copy(deep=True)
            return responder

    def get_responder(self, responder_id: str) -> Optional[Responder]:
        with self._lock:
            r = self._responders.get(responder_id)
            return r.model_copy(deep=True) if r else None

    def list_responders(self) -> list[Responder]:
        with self._lock:
            return [
                r.model_copy(deep=True)
                for r in sorted(self._responders.values(), key=lambda r: r.responder_id)
            ]

    def save_task(self, task: TaskAssignment, expected_version: Optional[int] = None) -> TaskAssignment:
        with self._lock:
            existing = self._tasks.get(task.task_id)
            if expected_version is not None and existing is not None:
                if existing.version != expected_version:
                    raise OptimisticConcurrencyError(
                        f"Task {task.task_id} version mismatch: expected {expected_version}, got {existing.version}"
                    )
            self._tasks[task.task_id] = task.model_copy(deep=True)
            return task

    def get_task(self, task_id: str) -> Optional[TaskAssignment]:
        with self._lock:
            t = self._tasks.get(task_id)
            return t.model_copy(deep=True) if t else None

    def list_tasks(self, responder_id: Optional[str] = None, status: Optional[str] = None) -> list[TaskAssignment]:
        with self._lock:
            items = list(self._tasks.values())
            if responder_id:
                items = [t for t in items if t.responder_id == responder_id]
            if status:
                items = [t for t in items if t.status.value == status]
            return [t.model_copy(deep=True) for t in sorted(items, key=lambda t: (t.rank, t.task_id))]

    def save_checkin(self, checkin: CheckIn) -> CheckIn:
        with self._lock:
            self._checkins[checkin.checkin_id] = checkin.model_copy(deep=True)
            return checkin

    def get_checkin(self, checkin_id: str) -> Optional[CheckIn]:
        with self._lock:
            c = self._checkins.get(checkin_id)
            return c.model_copy(deep=True) if c else None

    def list_checkins(self, household_id: Optional[str] = None, review_required: Optional[bool] = None) -> list[CheckIn]:
        with self._lock:
            items = list(self._checkins.values())
            if household_id:
                items = [c for c in items if c.household_id == household_id]
            if review_required is not None:
                items = [c for c in items if c.parsed is not None and c.parsed.review_required == review_required]
            return [c.model_copy(deep=True) for c in sorted(items, key=lambda c: c.submitted_at, reverse=True)]

    def save_simulation(self, sim: SimulationRun) -> SimulationRun:
        with self._lock:
            self._simulations[sim.simulation_id] = sim.model_copy(deep=True)
            return sim

    def get_simulation(self, simulation_id: str) -> Optional[SimulationRun]:
        with self._lock:
            s = self._simulations.get(simulation_id)
            return s.model_copy(deep=True) if s else None

    def list_simulations(self) -> list[SimulationRun]:
        with self._lock:
            return [
                s.model_copy(deep=True)
                for s in sorted(self._simulations.values(), key=lambda s: s.created_at, reverse=True)
            ]

    def append_audit(self, event: AuditEvent) -> AuditEvent:
        with self._lock:
            self._audit.append(event.model_copy(deep=True))
            return event

    def list_audit(self, entity_id: Optional[str] = None, limit: int = 200) -> list[AuditEvent]:
        with self._lock:
            items = self._audit if not entity_id else [a for a in self._audit if a.entity_id == entity_id]
            return [a.model_copy(deep=True) for a in sorted(items, key=lambda a: a.timestamp, reverse=True)[:limit]]

    def check_and_mark_idempotent(self, key: str) -> bool:
        with self._lock:
            if key in self._idempotency:
                return False
            self._idempotency.add(key)
            return True


class InMemoryEventBus(EventBusPort):
    def __init__(self) -> None:
        self.published: list[EventEnvelope] = []

    def publish(self, envelope: EventEnvelope) -> None:
        self.published.append(envelope.model_copy(deep=True))


class InMemoryStorage(StoragePort):
    def __init__(self) -> None:
        self._objects: dict[str, dict[str, Any]] = {}

    def put_json(self, key: str, payload: dict[str, Any]) -> str:
        self._objects[key] = payload
        return f"memory://{key}"

    def get_json(self, key: str) -> Optional[dict[str, Any]]:
        return self._objects.get(key)
