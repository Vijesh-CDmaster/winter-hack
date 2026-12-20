"""FastAPI /api/v1 application for local development and hackathon live demo."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Any, Optional
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from winterready_api.service import (
    AuthorizationError,
    InvalidTransitionError,
    NotFoundError,
    WinterReadyService,
)
from winterready_domain.models import (
    CheckIn,
    ConsentRecord,
    Household,
    HouseholdPatch,
    SimulationConfig,
    SimulationRun,
    StrategyType,
    SystemEvent,
    TaskStatus,
    UserRole,
)
from winterready_domain.parser import parse_checkin_message
from winterready_simulation.battery import estimate_battery_runtime
from winterready_simulation.thermal import estimate_thermal_cooling

service = WinterReadyService(seed=int(os.getenv("DEFAULT_SIMULATION_SEED", "20261220")))


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Auto-seed deterministic Northpine Demo District on startup for zero-setup demo
    service.seed_demo(household_count=300, responder_count=10, active_outage_feeders=[])
    yield


app = FastAPI(
    title="WinterReady API (Hearthline + Relay)",
    version="1.0.0",
    description="Predictive winter risk estimation & human-supervised assistance coordination (SIMULATION PROTOTYPE).",
    lifespan=lifespan,
)

origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _error_response(status_code: int, code: str, message: str, details: Optional[dict[str, Any]] = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "correlation_id": uuid4().hex[:12], "details": details or {}}},
    )


@app.exception_handler(AuthorizationError)
async def _auth_handler(_: Request, exc: AuthorizationError) -> JSONResponse:
    return _error_response(403, "FORBIDDEN", str(exc))


@app.exception_handler(NotFoundError)
async def _not_found_handler(_: Request, exc: NotFoundError) -> JSONResponse:
    return _error_response(404, "NOT_FOUND", str(exc))


@app.exception_handler(InvalidTransitionError)
async def _invalid_transition_handler(_: Request, exc: InvalidTransitionError) -> JSONResponse:
    return _error_response(409, "INVALID_STATE", str(exc))


def _actor(x_demo_role: Optional[str], x_demo_actor: Optional[str]) -> tuple[str, UserRole]:
    raw_role = (x_demo_role or "coordinator").lower().strip()
    try:
        role = UserRole(raw_role)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid role: {raw_role}")
    actor = (x_demo_actor or f"demo-{role.value}").strip()
    return actor, role


def _actor_required(x_demo_role: Optional[str], x_demo_actor: Optional[str]) -> tuple[str, UserRole]:
    """Write endpoints require an explicit demo role. Missing role is unauthenticated."""
    if not x_demo_role or not x_demo_role.strip():
        raise AuthorizationError("Sign in with a role before changing WinterReady data.")
    return _actor(x_demo_role, x_demo_actor)


# --- Request Bodies ---

class ThermalReq(BaseModel):
    indoor_temp_c: Optional[float] = None
    outdoor_temp_c: Optional[float] = None
    tau_hours: Optional[float] = None
    danger_temp_c: float = 12.0
    heating_available: Optional[bool] = None
    power_available: Optional[bool] = None


class BatteryReq(BaseModel):
    capacity_wh: Optional[float] = Field(default=None, gt=0)
    health_factor: Optional[float] = Field(default=None, gt=0, le=1.0)
    current_soc: Optional[float] = Field(default=None, ge=0, le=1.0)
    power_watts: Optional[float] = Field(default=None, gt=0)
    safety_reserve_pct: float = Field(default=0.10, ge=0, lt=1.0)


class UncertaintyReq(BaseModel):
    household_id: str
    n_samples: int = Field(default=1000, ge=100, le=5000)
    seed: int = 20261220


class SimulateEventReq(BaseModel):
    action: str  # "start_storm" | "advance" | "trigger_outage" | "restore_outage"
    minutes: int = 60
    feeder_ids: list[str] = Field(default_factory=lambda: ["feeder-west", "feeder-river"])
    outdoor_temp_c: Optional[float] = None


class SchedulerRunReq(BaseModel):
    strategy: StrategyType = StrategyType.DYNAMIC_SLACK


class ApproveReq(BaseModel):
    task_id: str
    reason: str = ""


class OverrideReq(BaseModel):
    task_id: str
    new_responder_id: Optional[str] = None
    new_rank: Optional[int] = None
    reason: str


class ParseMsgReq(BaseModel):
    message: str


class ReviewReq(BaseModel):
    checkin_id: str
    notes: str = ""


class TaskActionReq(BaseModel):
    notes: str = ""


# --- Health & Summary ---

@app.get("/api/v1/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "winterready-api", "mode": "simulation"}


@app.get("/api/v1/summary")
def summary() -> dict[str, Any]:
    return service.get_dashboard_summary()


@app.post("/api/v1/demo/reset")
def reset_demo(
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    if role not in (UserRole.COORDINATOR, UserRole.ADMIN):
        raise AuthorizationError("Only coordinator or admin may reset the deterministic scenario.")
    result = service.seed_demo(household_count=300, responder_count=10, active_outage_feeders=[])
    service._audit("DEMO", actor_id, role, "demo_manual_reset", "Reset requested via UI")
    return result


# --- Households ---

@app.post("/api/v1/households")
def create_household(
    payload: Household,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    hh = service.register_household(payload, actor_id, role)
    return hh.model_dump(mode="json")


@app.get("/api/v1/households")
def list_households(service_area_id: Optional[str] = None) -> dict[str, Any]:
    households = service.repo.list_households(service_area_id=service_area_id)
    preds = {p.household_id: p for p in service.repo.list_predictions()}
    items = []
    for hh in households:
        pred = preds.get(hh.household_id)
        items.append({
            "household": hh.model_dump(mode="json"),
            "prediction": pred.model_dump(mode="json") if pred else None,
        })
    return {"items": items, "total": len(items), "is_simulation": True}


@app.get("/api/v1/households/{household_id}")
def get_household(household_id: str) -> dict[str, Any]:
    hh = service.repo.get_household(household_id)
    if not hh:
        raise NotFoundError(f"Household {household_id} not found")
    pred = service.repo.get_prediction(household_id)
    checkins = service.repo.list_checkins(household_id=household_id)
    tasks = [t for t in service.repo.list_tasks() if t.household_id == household_id]
    return {
        "household": hh.model_dump(mode="json"),
        "prediction": pred.model_dump(mode="json") if pred else None,
        "checkins": [c.model_dump(mode="json") for c in checkins],
        "tasks": [t.model_dump(mode="json") for t in tasks],
    }


@app.patch("/api/v1/households/{household_id}")
def update_household(
    household_id: str,
    patch: HouseholdPatch,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.patch_household(household_id, patch, actor_id, role).model_dump(mode="json")


@app.post("/api/v1/households/{household_id}/consent")
def update_consent(
    household_id: str,
    consent: ConsentRecord,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.update_consent(household_id, consent, actor_id, role).model_dump(mode="json")


# --- Events ---

@app.post("/api/v1/events")
def create_event(
    event: SystemEvent,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.create_event(event, actor_id, role).model_dump(mode="json")


@app.get("/api/v1/events")
def list_events() -> dict[str, Any]:
    return {"items": [e.model_dump(mode="json") for e in service.repo.list_events()]}


@app.get("/api/v1/events/{event_id}")
def get_event(event_id: str) -> dict[str, Any]:
    evt = service.repo.get_event(event_id)
    if not evt:
        raise NotFoundError(f"Event {event_id} not found")
    return evt.model_dump(mode="json")


@app.post("/api/v1/events/simulate")
def simulate_event(
    req: SimulateEventReq,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    if req.action == "start_storm":
        evt = service.create_event(
            SystemEvent(
                event_type="winter_storm",
                outdoor_temp_c=req.outdoor_temp_c if req.outdoor_temp_c is not None else -12.0,
                severity="severe",
                description="Simulated winter storm started (Northpine Demo District).",
            ),
            actor_id,
            role,
        )
        return {"event": evt.model_dump(mode="json"), "summary": service.get_dashboard_summary()}
    if req.action == "advance":
        state = service.advance_storm(req.minutes, actor_id, role)
        return {"state": state, "summary": service.get_dashboard_summary()}
    if req.action == "trigger_outage":
        evt = service.create_event(
            SystemEvent(
                event_type="power_outage",
                feeder_ids=req.feeder_ids,
                severity="severe",
                description=f"Simulated outage on feeders: {', '.join(req.feeder_ids)}.",
            ),
            actor_id,
            role,
        )
        return {"event": evt.model_dump(mode="json"), "summary": service.get_dashboard_summary()}
    if req.action == "restore_outage":
        evt = service.create_event(
            SystemEvent(
                event_type="outage_restored",
                feeder_ids=req.feeder_ids,
                severity="advisory",
                description=f"Simulated power restoration on feeders: {', '.join(req.feeder_ids)}.",
            ),
            actor_id,
            role,
        )
        return {"event": evt.model_dump(mode="json"), "summary": service.get_dashboard_summary()}
    raise HTTPException(status_code=400, detail=f"Unknown simulation action: {req.action}")


# --- Predictions ---

@app.post("/api/v1/predictions/thermal")
def predict_thermal(req: ThermalReq) -> dict[str, Any]:
    return estimate_thermal_cooling(
        indoor_temp_c=req.indoor_temp_c,
        outdoor_temp_c=req.outdoor_temp_c,
        tau_hours=req.tau_hours,
        danger_temp_c=req.danger_temp_c,
        heating_available=req.heating_available,
        power_available=req.power_available,
    ).model_dump(mode="json")


@app.post("/api/v1/predictions/battery")
def predict_battery(req: BatteryReq) -> dict[str, Any]:
    return estimate_battery_runtime(
        capacity_wh=req.capacity_wh,
        health_factor=req.health_factor,
        current_soc=req.current_soc,
        power_watts=req.power_watts,
        safety_reserve_pct=req.safety_reserve_pct,
    ).model_dump(mode="json")


@app.post("/api/v1/predictions/uncertainty")
def predict_uncertainty(req: UncertaintyReq) -> dict[str, Any]:
    hh = service.repo.get_household(req.household_id)
    if not hh:
        raise NotFoundError(f"Household {req.household_id} not found")
    pred = service._predict_single(hh, n_samples=req.n_samples, seed=req.seed)
    service.repo.save_prediction(pred)
    return pred.model_dump(mode="json")


@app.post("/api/v1/predictions/recompute")
def recompute_predictions() -> dict[str, Any]:
    results = service.recompute_all_predictions(n_samples=500, seed=service.default_seed)
    return {"recomputed": len(results), "summary": service.get_dashboard_summary()}


# --- Scheduler ---

@app.post("/api/v1/scheduler/run")
def run_sched(
    req: SchedulerRunReq,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    res = service.run_assignment_scheduler(strategy=req.strategy, actor_id=actor_id, actor_role=role)
    return {
        "recommended_count": res["recommended_count"],
        "solver_used": res["solver_used"],
        "tasks": [t.model_dump(mode="json") for t in res["tasks"]],
    }


@app.get("/api/v1/scheduler/queue")
def get_queue(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
    households = {h.household_id: h for h in service.repo.list_households()}
    preds = {p.household_id: p for p in service.repo.list_predictions()}
    tasks: dict[str, Any] = {}
    for t in sorted(service.repo.list_tasks(), key=lambda x: (x.created_at, x.version)):
        tasks[t.household_id] = t

    risk_order = {"critical": 0, "urgent": 1, "watch": 2, "unknown": 3, "stable": 4}
    rows = []
    for hh_id, hh in households.items():
        p = preds.get(hh_id)
        t = tasks.get(hh_id)
        rows.append({
            "household_id": hh_id,
            "display_label": hh.display_label,
            "service_area_id": hh.service_area_id,
            "feeder_id": hh.feeder_id,
            "power_available": hh.power_available,
            "last_checkin_status": hh.last_checkin_status.value,
            "risk_level": p.risk_level.value if p else "unknown",
            "hazard_driver": p.hazard_driver.value if p else "unknown",
            "t_danger_p10_min": p.t_danger_p10_min if p else None,
            "t_danger_p50_min": p.t_danger_p50_min if p else None,
            "t_danger_p90_min": p.t_danger_p90_min if p else None,
            "slack_p10_min": p.slack_p10_min if p else None,
            "estimated_travel_min": p.estimated_travel_min if p else None,
            "reason": p.reason if p else "Insufficient data",
            "unknown_fields": p.unknown_fields if p else ["all"],
            "task": t.model_dump(mode="json") if t else None,
        })

    rows.sort(
        key=lambda r: (
            risk_order.get(r["risk_level"], 5),
            r["slack_p10_min"] if r["slack_p10_min"] is not None else 1e9,
            r["t_danger_p10_min"] if r["t_danger_p10_min"] is not None else 1e9,
            r["household_id"],
        )
    )
    return {"items": rows[:limit], "total": len(rows), "solver_used": service.last_solver_used}


@app.get("/api/v1/scheduler/explain/{household_or_task_id}")
def explain(household_or_task_id: str) -> dict[str, Any]:
    task = service.repo.get_task(household_or_task_id)
    hh_id = task.household_id if task else household_or_task_id
    if task is None:
        household_tasks = [
            t for t in service.repo.list_tasks() if t.household_id == household_or_task_id
        ]
        if household_tasks:
            task = max(household_tasks, key=lambda t: (t.created_at, t.version))
    hh = service.repo.get_household(hh_id)
    if not hh:
        raise NotFoundError(f"Record {household_or_task_id} not found")
    pred = service.repo.get_prediction(hh_id)
    return {
        "household": hh.model_dump(mode="json"),
        "prediction": pred.model_dump(mode="json") if pred else None,
        "task": task.model_dump(mode="json") if task else None,
        "human_approval_required": True,
        "safety_notice": "Estimates include unvalidated placeholder thresholds. Human coordinator decides assignment.",
    }


@app.post("/api/v1/scheduler/override")
def override(
    req: OverrideReq,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.override_task(
        req.task_id, req.new_responder_id, req.reason, actor_id, role, new_rank=req.new_rank
    ).model_dump(mode="json")


@app.post("/api/v1/scheduler/approve")
def approve(
    req: ApproveReq,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.approve_task(req.task_id, actor_id, role, req.reason).model_dump(mode="json")


# --- Check-ins ---

@app.post("/api/v1/check-ins")
def create_checkin(
    checkin: CheckIn,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    res = service.submit_checkin(checkin, actor_id, role)
    return {
        "checkin": res["checkin"].model_dump(mode="json"),
        "prediction": res["prediction"].model_dump(mode="json"),
        "previous_risk": res["previous_risk"].value if res["previous_risk"] else None,
    }


@app.get("/api/v1/check-ins")
def list_checkins(household_id: Optional[str] = None, review_required: Optional[bool] = None) -> dict[str, Any]:
    items = service.repo.list_checkins(household_id=household_id, review_required=review_required)
    return {"items": [c.model_dump(mode="json") for c in items]}


@app.post("/api/v1/check-ins/parse")
def parse_checkin(req: ParseMsgReq) -> dict[str, Any]:
    return parse_checkin_message(req.message).model_dump(mode="json")


@app.post("/api/v1/check-ins/review")
def review_checkin(
    req: ReviewReq,
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.review_checkin(req.checkin_id, actor_id, role, req.notes).model_dump(mode="json")


# --- Responders & Tasks ---

@app.get("/api/v1/responders")
def list_responders() -> dict[str, Any]:
    return {"items": [r.model_dump(mode="json") for r in service.repo.list_responders()]}


@app.get("/api/v1/responders/{responder_id}/tasks")
def list_responder_tasks(responder_id: str) -> dict[str, Any]:
    tasks = [
        t
        for t in service.repo.list_tasks(responder_id=responder_id)
        if t.status.value not in ("recommended", "cancelled")  # Unapproved tasks never reach responders
    ]
    # Minimal household context respecting consent
    enriched = []
    for t in tasks:
        hh = service.repo.get_household(t.household_id)
        share_loc = bool(hh and hh.consent and hh.consent.is_active() and hh.consent.share_location)
        enriched.append({
            **t.model_dump(mode="json"),
            "latitude": hh.latitude if (hh and share_loc) else None,
            "longitude": hh.longitude if (hh and share_loc) else None,
            "support_needs": hh.support_needs if (hh and hh.consent and hh.consent.is_active()) else [],
            "consent_active": bool(hh and hh.consent and hh.consent.is_active()),
        })
    return {"items": enriched}


@app.post("/api/v1/tasks/{task_id}/accept")
def accept_task(
    task_id: str,
    req: TaskActionReq = TaskActionReq(),
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.transition_task(task_id, TaskStatus.ACCEPTED, actor_id, role, req.notes).model_dump(mode="json")


@app.post("/api/v1/tasks/{task_id}/reject")
def reject_task(
    task_id: str,
    req: TaskActionReq = TaskActionReq(),
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.transition_task(task_id, TaskStatus.REJECTED, actor_id, role, req.notes).model_dump(mode="json")


@app.post("/api/v1/tasks/{task_id}/arrive")
def arrive_task(
    task_id: str,
    req: TaskActionReq = TaskActionReq(),
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.transition_task(task_id, TaskStatus.ARRIVED, actor_id, role, req.notes).model_dump(mode="json")


@app.post("/api/v1/tasks/{task_id}/complete")
def complete_task(
    task_id: str,
    req: TaskActionReq = TaskActionReq(),
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.transition_task(task_id, TaskStatus.COMPLETED, actor_id, role, req.notes).model_dump(mode="json")


@app.post("/api/v1/tasks/{task_id}/unable")
def unable_task(
    task_id: str,
    req: TaskActionReq = TaskActionReq(),
    x_demo_role: Optional[str] = Header(default=None),
    x_demo_actor: Optional[str] = Header(default=None),
) -> dict[str, Any]:
    actor_id, role = _actor_required(x_demo_role, x_demo_actor)
    return service.transition_task(task_id, TaskStatus.UNABLE, actor_id, role, req.notes).model_dump(mode="json")


# --- Simulations & Audit ---

@app.post("/api/v1/simulations")
def create_sim(config: SimulationConfig = SimulationConfig()) -> dict[str, Any]:
    sim = SimulationRun(config=config)
    service.repo.save_simulation(sim)
    return sim.model_dump(mode="json")


@app.post("/api/v1/simulations/{simulation_id}/run")
def run_sim(simulation_id: str) -> dict[str, Any]:
    return service.run_strategy_comparison(simulation_id).model_dump(mode="json")


@app.get("/api/v1/simulations/{simulation_id}")
def get_sim(simulation_id: str) -> dict[str, Any]:
    sim = service.repo.get_simulation(simulation_id)
    if not sim:
        raise NotFoundError(f"Simulation {simulation_id} not found")
    return sim.model_dump(mode="json")


@app.post("/api/v1/simulations/{simulation_id}/compare")
def compare_sim(simulation_id: str) -> dict[str, Any]:
    if simulation_id == "latest":
        return service.run_strategy_comparison(None).model_dump(mode="json")
    return service.run_strategy_comparison(simulation_id).model_dump(mode="json")


@app.post("/api/v1/simulations/{simulation_id}/replay")
def replay_sim(simulation_id: str) -> dict[str, Any]:
    sim = service.repo.get_simulation(simulation_id)
    if not sim:
        raise NotFoundError(f"Simulation {simulation_id} not found")
    return service.run_strategy_comparison(simulation_id).model_dump(mode="json")


@app.get("/api/v1/audit")
def get_audit(entity_id: Optional[str] = None, limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
    return {"items": [a.model_dump(mode="json") for a in service.repo.list_audit(entity_id=entity_id, limit=limit)]}
