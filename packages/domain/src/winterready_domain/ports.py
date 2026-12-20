"""Repository, event bus, and object storage ports (hexagonal architecture)."""

from __future__ import annotations

from abc import ABC, abstractmethod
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


class RepositoryPort(ABC):
    """Unified persistence contract implemented by InMemory, DynamoDB, and Postgres/PostGIS."""

    # Households
    @abstractmethod
    def save_household(self, household: Household) -> Household: ...

    @abstractmethod
    def get_household(self, household_id: str) -> Optional[Household]: ...

    @abstractmethod
    def list_households(self, service_area_id: Optional[str] = None) -> list[Household]: ...

    # Events
    @abstractmethod
    def save_event(self, event: SystemEvent) -> SystemEvent: ...

    @abstractmethod
    def get_event(self, event_id: str) -> Optional[SystemEvent]: ...

    @abstractmethod
    def list_events(self) -> list[SystemEvent]: ...

    # Predictions
    @abstractmethod
    def save_prediction(self, prediction: PredictionResult) -> PredictionResult: ...

    @abstractmethod
    def get_prediction(self, household_id: str, run_id: str = "latest") -> Optional[PredictionResult]: ...

    @abstractmethod
    def list_predictions(self, run_id: str = "latest") -> list[PredictionResult]: ...

    # Responders
    @abstractmethod
    def save_responder(self, responder: Responder) -> Responder: ...

    @abstractmethod
    def get_responder(self, responder_id: str) -> Optional[Responder]: ...

    @abstractmethod
    def list_responders(self) -> list[Responder]: ...

    # Tasks
    @abstractmethod
    def save_task(self, task: TaskAssignment, expected_version: Optional[int] = None) -> TaskAssignment: ...

    @abstractmethod
    def get_task(self, task_id: str) -> Optional[TaskAssignment]: ...

    @abstractmethod
    def list_tasks(self, responder_id: Optional[str] = None, status: Optional[str] = None) -> list[TaskAssignment]: ...

    # Check-ins
    @abstractmethod
    def save_checkin(self, checkin: CheckIn) -> CheckIn: ...

    @abstractmethod
    def get_checkin(self, checkin_id: str) -> Optional[CheckIn]: ...

    @abstractmethod
    def list_checkins(self, household_id: Optional[str] = None, review_required: Optional[bool] = None) -> list[CheckIn]: ...

    # Simulations
    @abstractmethod
    def save_simulation(self, sim: SimulationRun) -> SimulationRun: ...

    @abstractmethod
    def get_simulation(self, simulation_id: str) -> Optional[SimulationRun]: ...

    @abstractmethod
    def list_simulations(self) -> list[SimulationRun]: ...

    # Audit
    @abstractmethod
    def append_audit(self, event: AuditEvent) -> AuditEvent: ...

    @abstractmethod
    def list_audit(self, entity_id: Optional[str] = None, limit: int = 200) -> list[AuditEvent]: ...

    # Idempotency
    @abstractmethod
    def check_and_mark_idempotent(self, key: str) -> bool: ...

    @abstractmethod
    def clear_all(self) -> None: ...


class EventBusPort(ABC):
    @abstractmethod
    def publish(self, envelope: EventEnvelope) -> None: ...


class StoragePort(ABC):
    @abstractmethod
    def put_json(self, key: str, payload: dict[str, Any]) -> str: ...

    @abstractmethod
    def get_json(self, key: str) -> Optional[dict[str, Any]]: ...
