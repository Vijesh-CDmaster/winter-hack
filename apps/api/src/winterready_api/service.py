"""Shared WinterReady application service — reused identically by FastAPI and AWS Lambda."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from winterready_adapters.memory import InMemoryEventBus, InMemoryRepository, InMemoryStorage
from winterready_domain.models import (
    AuditEvent,
    CheckIn,
    CheckInStatus,
    ConsentRecord,
    EventEnvelope,
    EventType,
    Household,
    HouseholdPatch,
    PredictionResult,
    Responder,
    SimulationConfig,
    SimulationRun,
    StrategyType,
    SystemEvent,
    TaskAssignment,
    TaskStatus,
    UserRole,
    utc_now,
)
from winterready_domain.parser import parse_checkin_message
from winterready_domain.ports import EventBusPort, RepositoryPort, StoragePort
from winterready_simulation.geo import estimate_travel_time_min
from winterready_simulation.monte_carlo import compute_household_prediction
from winterready_simulation.scheduler import compare_strategies, run_scheduler
from winterready_simulation.synthetic import generate_synthetic_town, storm_outdoor_temp_c


class AuthorizationError(PermissionError):
    """Raised when an actor lacks permission for a safety-critical action."""


class NotFoundError(KeyError):
    """Raised when a requested entity does not exist."""


class InvalidTransitionError(RuntimeError):
    """Raised when an action is not valid for the current state of an entity."""


class WinterReadyService:
    """Hexagonal application service enforcing all safety invariants & audit logging."""

    def __init__(
        self,
        repo: Optional[RepositoryPort] = None,
        bus: Optional[EventBusPort] = None,
        storage: Optional[StoragePort] = None,
        seed: int = 20261220,
    ) -> None:
        self.repo: RepositoryPort = repo or InMemoryRepository()
        self.bus: EventBusPort = bus or InMemoryEventBus()
        self.storage: StoragePort = storage or InMemoryStorage()
        self.default_seed = seed
        self.outdoor_temp_c: float = -2.0
        self.active_outage_feeders: list[str] = []
        self.storm_active: bool = False
        self.storm_elapsed_min: int = 0
        self.last_recompute_at: datetime = utc_now()
        self.last_solver_used: str = "not_run"

    def _audit(
        self,
        entity_id: str,
        actor_id: str,
        actor_role: UserRole,
        action: str,
        reason: str = "",
        details: Optional[dict[str, Any]] = None,
    ) -> AuditEvent:
        evt = AuditEvent(
            entity_id=entity_id,
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            reason=reason,
            details=details or {},
        )
        self.repo.append_audit(evt)
        return evt

    def _emit(self, event_type: EventType, entity_id: str, data: Optional[dict[str, Any]] = None) -> None:
        self.bus.publish(
            EventEnvelope(event_type=event_type, entity_id=entity_id, data=data or {})
        )

    def _require_role(self, role: UserRole, allowed: set[UserRole], action: str) -> None:
        if role not in allowed:
            raise AuthorizationError(
                f"Role '{role.value}' is not authorized to perform '{action}'. Human coordinator/admin required."
            )

    def seed_demo(
        self,
        seed: Optional[int] = None,
        household_count: int = 300,
        responder_count: int = 10,
        active_outage_feeders: Optional[list[str]] = None,
        outdoor_temp_c: float = -2.0,
    ) -> dict[str, Any]:
        """Reset repository to a deterministic synthetic town state."""
        use_seed = seed if seed is not None else self.default_seed
        self.repo.clear_all()
        self.active_outage_feeders = list(active_outage_feeders or [])
        self.outdoor_temp_c = outdoor_temp_c
        self.storm_active = False
        self.storm_elapsed_min = 0

        households, responders = generate_synthetic_town(
            seed=use_seed,
            household_count=household_count,
            responder_count=responder_count,
            active_outage_feeders=self.active_outage_feeders,
        )
        for hh in households:
            self.repo.save_household(hh)
        for resp in responders:
            self.repo.save_responder(resp)

        # Initial baseline predictions & recommended queue
        self.recompute_all_predictions(n_samples=400, seed=use_seed)
        self.run_assignment_scheduler(
            strategy=StrategyType.DYNAMIC_SLACK,
            actor_id="system-seed",
            actor_role=UserRole.ADMIN,
        )
        self._audit(
            entity_id="DEMO",
            actor_id="system-seed",
            actor_role=UserRole.ADMIN,
            action="demo_reset",
            reason="Deterministic synthetic town initialized",
            details={"seed": use_seed, "households": household_count, "responders": responder_count},
        )
        return {
            "seed": use_seed,
            "household_count": household_count,
            "responder_count": responder_count,
            "outdoor_temp_c": self.outdoor_temp_c,
            "active_outage_feeders": self.active_outage_feeders,
        }

    # --- Households & Consent ---

    def register_household(self, household: Household, actor_id: str, actor_role: UserRole) -> Household:
        household.is_synthetic = True
        if household.consent is not None:
            household.consent.household_id = household.household_id
        self.repo.save_household(household)
        pred = self._predict_single(household, n_samples=500, seed=self.default_seed)
        self.repo.save_prediction(pred)
        self._audit(household.household_id, actor_id, actor_role, "household_registered", "New household enrolled")
        self._emit(EventType.HOUSEHOLD_REGISTERED, household.household_id, {"area": household.service_area_id})
        return household

    def patch_household(
        self, household_id: str, patch: HouseholdPatch, actor_id: str, actor_role: UserRole
    ) -> Household:
        hh = self.repo.get_household(household_id)
        if not hh:
            raise NotFoundError(f"Household {household_id} not found")
        updates = patch.model_dump(exclude_none=True)
        hh = hh.model_copy(update=updates)
        if patch.indoor_temp_c is not None:
            hh.last_temp_updated_at = utc_now()
        self.repo.save_household(hh)
        pred = self._predict_single(hh, n_samples=500, seed=self.default_seed)
        self.repo.save_prediction(pred)
        self._audit(household_id, actor_id, actor_role, "household_updated", f"Updated fields: {list(updates.keys())}")
        return hh

    def update_consent(
        self, household_id: str, consent: ConsentRecord, actor_id: str, actor_role: UserRole
    ) -> Household:
        hh = self.repo.get_household(household_id)
        if not hh:
            raise NotFoundError(f"Household {household_id} not found")
        consent.household_id = household_id
        hh.consent = consent
        self.repo.save_household(hh)
        self._audit(
            household_id,
            actor_id,
            actor_role,
            "consent_updated",
            f"Active={consent.is_active()}, share_location={consent.share_location}",
        )
        self._emit(EventType.CONSENT_UPDATED, household_id, {"active": consent.is_active()})
        return hh

    # --- Events & Storm Simulation ---

    def create_event(self, event: SystemEvent, actor_id: str, actor_role: UserRole) -> SystemEvent:
        self._require_role(actor_role, {UserRole.COORDINATOR, UserRole.ADMIN}, "create_event")
        event.is_synthetic = True
        self.repo.save_event(event)

        if event.outdoor_temp_c is not None:
            self.outdoor_temp_c = event.outdoor_temp_c

        if event.event_type == "winter_storm":
            self.storm_active = True
            self._emit(EventType.WEATHER_EVENT_CREATED, event.event_id, {"outdoor_temp_c": self.outdoor_temp_c})
        elif event.event_type == "power_outage":
            for f in event.feeder_ids:
                if f not in self.active_outage_feeders:
                    self.active_outage_feeders.append(f)
            self._apply_outages_to_households()
            self._emit(EventType.OUTAGE_STARTED, event.event_id, {"feeders": event.feeder_ids})
        elif event.event_type == "outage_restored":
            restore = set(event.feeder_ids) if event.feeder_ids else set(self.active_outage_feeders)
            self.active_outage_feeders = [f for f in self.active_outage_feeders if f not in restore]
            self._apply_outages_to_households()
            self._emit(EventType.OUTAGE_ENDED, event.event_id, {"feeders": list(restore)})

        self.recompute_all_predictions(n_samples=400, seed=self.default_seed)
        self._audit(
            event.event_id,
            actor_id,
            actor_role,
            f"event_{event.event_type}",
            event.description or f"Simulated event ({event.event_type})",
            details={"outdoor_temp_c": self.outdoor_temp_c, "active_feeders": self.active_outage_feeders},
        )
        return event

    def advance_storm(self, minutes: int, actor_id: str, actor_role: UserRole) -> dict[str, Any]:
        self._require_role(actor_role, {UserRole.COORDINATOR, UserRole.ADMIN}, "advance_storm")
        self.storm_active = True
        self.storm_elapsed_min += max(0, minutes)
        self.outdoor_temp_c = storm_outdoor_temp_c(self.storm_elapsed_min)
        # Age indoor temps slightly for households without power
        for hh in self.repo.list_households():
            if hh.power_available is False and hh.indoor_temp_c is not None and hh.tau_hours:
                dt_h = minutes / 60.0
                # Smooth exponential step toward outdoor_temp_c
                import math

                hh.indoor_temp_c = round(
                    self.outdoor_temp_c + (hh.indoor_temp_c - self.outdoor_temp_c) * math.exp(-dt_h / hh.tau_hours),
                    1,
                )
                hh.last_temp_updated_at = utc_now()
                self.repo.save_household(hh)
        self.recompute_all_predictions(n_samples=400, seed=self.default_seed)
        self._audit(
            "STORM",
            actor_id,
            actor_role,
            "storm_advanced",
            f"Advanced +{minutes}m to T+{self.storm_elapsed_min}m (outdoor {self.outdoor_temp_c}°C)",
        )
        return {
            "storm_active": self.storm_active,
            "storm_elapsed_min": self.storm_elapsed_min,
            "outdoor_temp_c": self.outdoor_temp_c,
            "active_outage_feeders": self.active_outage_feeders,
        }

    def _apply_outages_to_households(self) -> None:
        out_set = set(self.active_outage_feeders)
        for hh in self.repo.list_households():
            new_power = hh.feeder_id not in out_set
            if hh.power_available != new_power:
                hh.power_available = new_power
                if not new_power:
                    hh.heating_available = False
                else:
                    hh.heating_available = True
                self.repo.save_household(hh)

    # --- Predictions ---

    def _nearest_travel_min(self, hh: Household, responders: list[Responder]) -> Optional[float]:
        avail = [r for r in responders if r.available]
        if not avail:
            return None
        return min(
            estimate_travel_time_min(hh.latitude, hh.longitude, r.latitude, r.longitude)
            for r in avail
        )

    def _predict_single(
        self,
        hh: Household,
        n_samples: int = 1000,
        seed: Optional[int] = None,
        responders: Optional[list[Responder]] = None,
    ) -> PredictionResult:
        resps = responders if responders is not None else self.repo.list_responders()
        travel = self._nearest_travel_min(hh, resps)
        return compute_household_prediction(
            household=hh,
            outdoor_temp_c=self.outdoor_temp_c,
            estimated_travel_min=travel,
            estimated_service_min=20.0,
            seed=seed if seed is not None else self.default_seed,
            n_samples=n_samples,
        )

    def recompute_all_predictions(self, n_samples: int = 500, seed: Optional[int] = None) -> list[PredictionResult]:
        resps = self.repo.list_responders()
        results: list[PredictionResult] = []
        for hh in self.repo.list_households():
            pred = self._predict_single(hh, n_samples=n_samples, seed=seed, responders=resps)
            self.repo.save_prediction(pred)
            results.append(pred)
        self.last_recompute_at = utc_now()
        self._emit(EventType.PREDICTION_COMPLETED, "ALL", {"count": len(results)})
        return results

    # --- Check-ins ---

    def submit_checkin(self, checkin: CheckIn, actor_id: str, actor_role: UserRole) -> dict[str, Any]:
        hh = self.repo.get_household(checkin.household_id)
        if not hh:
            raise NotFoundError(f"Household {checkin.household_id} not found")

        checkin.consent_verified = bool(hh.consent and hh.consent.is_active())
        if checkin.message:
            checkin.parsed = parse_checkin_message(checkin.message)
        self.repo.save_checkin(checkin)

        # Update household with explicit resident inputs only (never guess)
        hh.last_checkin_status = checkin.status
        hh.last_checkin_at = checkin.submitted_at
        if checkin.heating_available is not None:
            hh.heating_available = checkin.heating_available
        elif checkin.parsed and checkin.parsed.heating_available is not None:
            hh.heating_available = checkin.parsed.heating_available
        if checkin.power_available is not None:
            hh.power_available = checkin.power_available
        elif checkin.parsed and checkin.parsed.power_available is not None:
            hh.power_available = checkin.parsed.power_available
        if checkin.reported_temp_c is not None:
            hh.indoor_temp_c = checkin.reported_temp_c
            hh.indoor_temp_source = "resident_checkin"
            hh.last_temp_updated_at = utc_now()
        elif checkin.parsed and checkin.parsed.reported_temp_c is not None:
            hh.indoor_temp_c = checkin.parsed.reported_temp_c
            hh.indoor_temp_source = "resident_message_parsed"
            hh.last_temp_updated_at = utc_now()
        if checkin.battery_soc is not None and hh.devices:
            hh.devices[0].current_soc = checkin.battery_soc

        self.repo.save_household(hh)
        old_pred = self.repo.get_prediction(hh.household_id)
        new_pred = self._predict_single(hh, n_samples=1000, seed=self.default_seed)
        self.repo.save_prediction(new_pred)

        self._audit(
            hh.household_id,
            actor_id,
            actor_role,
            "checkin_received",
            f"Status={checkin.status.value}; risk {old_pred.risk_level.value if old_pred else 'none'} -> {new_pred.risk_level.value}",
            details={"checkin_id": checkin.checkin_id, "review_required": bool(checkin.parsed and checkin.parsed.review_required)},
        )
        self._emit(EventType.CHECKIN_RECEIVED, hh.household_id, {"status": checkin.status.value})
        return {"checkin": checkin, "prediction": new_pred, "previous_risk": old_pred.risk_level if old_pred else None}

    def review_checkin(self, checkin_id: str, actor_id: str, actor_role: UserRole, notes: str = "") -> CheckIn:
        self._require_role(actor_role, {UserRole.COORDINATOR, UserRole.ADMIN}, "review_checkin")
        chk = self.repo.get_checkin(checkin_id)
        if not chk:
            raise NotFoundError(f"Check-in {checkin_id} not found")
        chk.reviewed_by = actor_id
        chk.reviewed_at = utc_now()
        if chk.parsed:
            chk.parsed.review_required = False
        self.repo.save_checkin(chk)
        self._audit(chk.household_id, actor_id, actor_role, "checkin_reviewed", notes or "Reviewed by coordinator")
        return chk

    # --- Scheduler & Human Approval ---

    def run_assignment_scheduler(
        self,
        strategy: StrategyType = StrategyType.DYNAMIC_SLACK,
        actor_id: str = "coordinator",
        actor_role: UserRole = UserRole.COORDINATOR,
    ) -> dict[str, Any]:
        self._require_role(actor_role, {UserRole.COORDINATOR, UserRole.ADMIN}, "run_scheduler")
        households = self.repo.list_households()
        preds = {p.household_id: p for p in self.repo.list_predictions()}
        responders = self.repo.list_responders()

        # Preserve already-approved/active tasks; replace only unapproved recommended tasks
        existing_tasks = self.repo.list_tasks()
        protected_hh = {
            t.household_id
            for t in existing_tasks
            if t.status in (TaskStatus.APPROVED, TaskStatus.ACCEPTED, TaskStatus.EN_ROUTE, TaskStatus.ARRIVED, TaskStatus.COMPLETED)
        }
        eligible_hh = [h for h in households if h.household_id not in protected_hh]

        # Cancel stale unapproved recommendations before generating a fresh set
        for t in existing_tasks:
            if t.household_id not in protected_hh and t.status == TaskStatus.RECOMMENDED:
                expected_v = t.version
                t.status = TaskStatus.CANCELLED
                t.version += 1
                t.updated_at = utc_now()
                self.repo.save_task(t, expected_version=expected_v)

        recommended, solver_used = run_scheduler(eligible_hh, preds, responders, strategy=strategy)
        self.last_solver_used = solver_used
        for t in recommended:
            t.status = TaskStatus.RECOMMENDED  # NEVER auto-approve
            self.repo.save_task(t)

        self._audit(
            "SCHEDULER",
            actor_id,
            actor_role,
            "scheduler_run",
            f"Generated {len(recommended)} recommended assignments via {solver_used}",
            details={"strategy": strategy.value, "solver_used": solver_used},
        )
        self._emit(EventType.ASSIGNMENT_RECOMMENDED, "SCHEDULER", {"count": len(recommended), "solver": solver_used})
        return {"recommended_count": len(recommended), "solver_used": solver_used, "tasks": recommended}

    def approve_task(self, task_id: str, actor_id: str, actor_role: UserRole, reason: str = "") -> TaskAssignment:
        self._require_role(actor_role, {UserRole.COORDINATOR, UserRole.ADMIN}, "approve_task")
        task = self.repo.get_task(task_id)
        if not task:
            raise NotFoundError(f"Task {task_id} not found")
        if task.status == TaskStatus.APPROVED:
            return task
        if task.status != TaskStatus.RECOMMENDED:
            raise InvalidTransitionError(
                f"Task {task_id} cannot be approved from status '{task.status.value}'. Only recommended tasks need approval."
            )
        expected_v = task.version
        task.status = TaskStatus.APPROVED
        task.approved_by = actor_id
        task.approved_at = utc_now()
        task.override_reason = reason or task.override_reason
        task.version += 1
        task.updated_at = utc_now()
        self.repo.save_task(task, expected_version=expected_v)

        resp = self.repo.get_responder(task.responder_id)
        if resp:
            resp.active_task_count += 1
            self.repo.save_responder(resp)

        self._audit(task.task_id, actor_id, actor_role, "assignment_approved", reason or "Human coordinator approved assignment")
        self._emit(EventType.ASSIGNMENT_APPROVED, task.task_id, {"household_id": task.household_id, "responder_id": task.responder_id})
        return task

    def override_task(
        self,
        task_id: str,
        new_responder_id: Optional[str],
        reason: str,
        actor_id: str,
        actor_role: UserRole,
        new_rank: Optional[int] = None,
    ) -> TaskAssignment:
        self._require_role(actor_role, {UserRole.COORDINATOR, UserRole.ADMIN}, "override_task")
        task = self.repo.get_task(task_id)
        if not task:
            raise NotFoundError(f"Task {task_id} not found")
        if task.status in (
            TaskStatus.COMPLETED,
            TaskStatus.UNABLE,
            TaskStatus.REJECTED,
            TaskStatus.CANCELLED,
        ):
            raise InvalidTransitionError(
                f"Task {task_id} is already closed ({task.status.value}) and cannot be overridden."
            )
        expected_v = task.version
        if new_responder_id:
            resp = self.repo.get_responder(new_responder_id)
            if not resp:
                raise NotFoundError(f"Responder {new_responder_id} not found")
            task.responder_id = resp.responder_id
            task.responder_name = resp.display_name
        if new_rank is not None:
            task.rank = max(1, new_rank)
        task.override_reason = reason
        task.version += 1
        task.updated_at = utc_now()
        self.repo.save_task(task, expected_version=expected_v)
        self._audit(task.task_id, actor_id, actor_role, "assignment_overridden", reason, details={"responder_id": task.responder_id, "rank": task.rank})
        self._emit(EventType.ASSIGNMENT_OVERRIDDEN, task.task_id, {"reason": reason})
        return task

    def transition_task(
        self,
        task_id: str,
        new_status: TaskStatus,
        actor_id: str,
        actor_role: UserRole,
        notes: str = "",
    ) -> TaskAssignment:
        self._require_role(actor_role, {UserRole.RESPONDER, UserRole.COORDINATOR, UserRole.ADMIN}, "transition_task")
        task = self.repo.get_task(task_id)
        if not task:
            raise NotFoundError(f"Task {task_id} not found")
        if new_status == TaskStatus.APPROVED:
            return self.approve_task(task_id, actor_id, actor_role, notes)
        if task.status == TaskStatus.RECOMMENDED:
            raise AuthorizationError(
                "Assignment requires human coordinator approval before a responder can act on it."
            )
        if task.status in (TaskStatus.COMPLETED, TaskStatus.UNABLE, TaskStatus.REJECTED, TaskStatus.CANCELLED):
            raise AuthorizationError(f"Task {task_id} is already closed ({task.status.value}).")
        expected_v = task.version
        task.status = new_status
        task.version += 1
        task.updated_at = utc_now()
        if new_status == TaskStatus.REJECTED:
            task.rejection_reason = notes
        elif new_status == TaskStatus.ARRIVED:
            task.arrived_at = utc_now()
            self._emit(EventType.RESPONDER_ARRIVED, task.task_id, {"household_id": task.household_id})
        elif new_status in (TaskStatus.COMPLETED, TaskStatus.UNABLE):
            task.completed_at = utc_now()
            task.outcome_notes = notes
            resp = self.repo.get_responder(task.responder_id)
            if resp and resp.active_task_count > 0:
                resp.active_task_count -= 1
                self.repo.save_responder(resp)
            self._emit(EventType.TASK_COMPLETED, task.task_id, {"status": new_status.value})
        self.repo.save_task(task, expected_version=expected_v)
        self._audit(task.task_id, actor_id, actor_role, f"task_{new_status.value}", notes or f"Transitioned to {new_status.value}")
        return task

    # --- Simulations & 3-Strategy Comparison ---

    def run_strategy_comparison(self, simulation_id: Optional[str] = None) -> SimulationRun:
        if simulation_id:
            sim = self.repo.get_simulation(simulation_id)
            if not sim:
                raise NotFoundError(f"Simulation {simulation_id} not found")
            cfg = sim.config
        else:
            cfg = SimulationConfig(
                seed=self.default_seed,
                outdoor_temp_start_c=self.outdoor_temp_c,
                outage_feeders=self.active_outage_feeders or ["feeder-west", "feeder-river"],
            )
            sim = SimulationRun(config=cfg, status="running")

        # Always compare on identical town + storm outage snapshot
        hh_list, resp_list = generate_synthetic_town(
            seed=cfg.seed,
            household_count=cfg.household_count,
            responder_count=cfg.responder_count,
            active_outage_feeders=cfg.outage_feeders,
        )
        preds: dict[str, PredictionResult] = {}
        for hh in hh_list:
            travel = self._nearest_travel_min(hh, resp_list)
            preds[hh.household_id] = compute_household_prediction(
                household=hh,
                outdoor_temp_c=cfg.outdoor_temp_min_c,
                estimated_travel_min=travel,
                estimated_service_min=cfg.service_duration_min,
                seed=cfg.seed,
                n_samples=cfg.monte_carlo_samples,
            )

        results, winner = compare_strategies(
            hh_list, preds, resp_list, service_duration_min=cfg.service_duration_min
        )
        sim.comparison = results
        sim.winner_strategy = winner
        sim.status = "completed"
        sim.outdoor_temp_c = cfg.outdoor_temp_min_c
        sim.active_outage_feeders = cfg.outage_feeders
        sim.completed_at = utc_now()
        self.repo.save_simulation(sim)
        self.storage.put_json(f"simulations/{sim.simulation_id}/comparison.json", sim.model_dump(mode="json"))
        self._audit(
            sim.simulation_id,
            "simulation-engine",
            UserRole.ADMIN,
            "strategy_comparison_completed",
            f"Winner={winner.value} (seed={cfg.seed})",
        )
        return sim

    def get_dashboard_summary(self) -> dict[str, Any]:
        households = self.repo.list_households()
        preds = {p.household_id: p for p in self.repo.list_predictions()}
        tasks = self.repo.list_tasks()
        responders = self.repo.list_responders()
        checkins = self.repo.list_checkins()

        risk_counts: dict[str, int] = {"unknown": 0, "stable": 0, "watch": 0, "urgent": 0, "critical": 0}
        for hh in households:
            p = preds.get(hh.household_id)
            rk = p.risk_level.value if p else "unknown"
            risk_counts[rk] = risk_counts.get(rk, 0) + 1

        unresolved = [
            hh.household_id
            for hh in households
            if hh.last_checkin_status == CheckInStatus.UNKNOWN
            or (preds.get(hh.household_id) and preds[hh.household_id].risk_level.value == "unknown")
        ]

        return {
            "is_simulation": True,
            "seed": self.default_seed,
            "outdoor_temp_c": self.outdoor_temp_c,
            "storm_active": self.storm_active,
            "storm_elapsed_min": self.storm_elapsed_min,
            "active_outage_feeders": self.active_outage_feeders,
            "total_households": len(households),
            "risk_counts": risk_counts,
            "unresolved_count": len(unresolved),
            "pending_approval_count": sum(1 for t in tasks if t.status == TaskStatus.RECOMMENDED),
            "approved_task_count": sum(1 for t in tasks if t.status in (TaskStatus.APPROVED, TaskStatus.ACCEPTED, TaskStatus.EN_ROUTE, TaskStatus.ARRIVED)),
            "completed_task_count": sum(1 for t in tasks if t.status == TaskStatus.COMPLETED),
            "available_responders": sum(1 for r in responders if r.available),
            "review_queue_count": sum(1 for c in checkins if c.parsed and c.parsed.review_required),
            "last_recompute_at": self.last_recompute_at.isoformat(),
            "last_solver_used": self.last_solver_used,
            "data_disclaimer": "SIMULATED SYNTHETIC DATA — Placeholder danger thresholds (12.0 °C). Not clinically validated.",
        }
