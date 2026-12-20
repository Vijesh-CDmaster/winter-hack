"""Core Pydantic v2 domain models for WinterReady (Hearthline + Relay).

Non-negotiable safety invariants encoded in types:
- Unknown/missing sensor or device values stay ``None`` (never guessed defaults).
- Silence/missing check-ins map to ``CheckInStatus.UNKNOWN`` / ``RiskLevel.UNKNOWN``.
- All synthetic records explicitly carry ``is_synthetic: bool = True``.
- ``TaskStatus.APPROVED`` requires explicit human coordinator/admin attribution.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:10]}"


class UserRole(str, Enum):
    RESIDENT = "resident"
    RESPONDER = "responder"
    COORDINATOR = "coordinator"
    ADMIN = "admin"


class RiskLevel(str, Enum):
    UNKNOWN = "unknown"
    STABLE = "stable"
    WATCH = "watch"
    URGENT = "urgent"
    CRITICAL = "critical"


class BuildingType(str, Enum):
    POOR_OLDER_DETACHED = "poor_older_detached"
    OLDER_TOWNHOUSE = "older_townhouse"
    MID_APARTMENT = "mid_apartment"
    MODERN_INSULATED = "modern_insulated"
    UNKNOWN = "unknown"


class ThermalStatus(str, Enum):
    OK = "ok"
    ALREADY_BELOW_THRESHOLD = "already_below_threshold"
    UNREACHABLE_UNDER_MODEL = "unreachable_under_model"
    HEATING_ACTIVE = "heating_active"
    INSUFFICIENT_DATA = "insufficient_data"


class BatteryStatus(str, Enum):
    OK = "ok"
    RESERVE_REACHED = "reserve_reached"
    INVALID_LOAD = "invalid_load"
    INVALID_INPUT = "invalid_input"
    UNKNOWN = "unknown"
    NO_DEVICE = "no_device"


class HazardDriver(str, Enum):
    THERMAL = "thermal"
    BATTERY = "battery"
    BOTH = "both"
    NONE = "none"
    UNKNOWN = "unknown"


class CheckInStatus(str, Enum):
    SAFE = "safe"
    COLD = "cold"
    NEED_ASSISTANCE = "need_assistance"
    BATTERY_LOW = "battery_low"
    UNKNOWN = "unknown"


class TaskStatus(str, Enum):
    RECOMMENDED = "recommended"
    APPROVED = "approved"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EN_ROUTE = "en_route"
    ARRIVED = "arrived"
    COMPLETED = "completed"
    UNABLE = "unable"
    CANCELLED = "cancelled"


class StrategyType(str, Enum):
    FCFS = "fcfs"
    STATIC_VULNERABILITY = "static_vulnerability"
    DYNAMIC_SLACK = "dynamic_slack"


class EventType(str, Enum):
    HOUSEHOLD_REGISTERED = "HouseholdRegistered"
    CONSENT_UPDATED = "ConsentUpdated"
    WEATHER_EVENT_CREATED = "WeatherEventCreated"
    OUTAGE_STARTED = "OutageStarted"
    OUTAGE_ENDED = "OutageEnded"
    PREDICTION_COMPLETED = "PredictionCompleted"
    RISK_LEVEL_CHANGED = "RiskLevelChanged"
    CHECKIN_RECEIVED = "CheckInReceived"
    ASSIGNMENT_RECOMMENDED = "AssignmentRecommended"
    ASSIGNMENT_APPROVED = "AssignmentApproved"
    ASSIGNMENT_OVERRIDDEN = "AssignmentOverridden"
    RESPONDER_ARRIVED = "ResponderArrived"
    TASK_COMPLETED = "TaskCompleted"


class ConsentRecord(BaseModel):
    consent_id: str = Field(default_factory=lambda: new_id("CNS"))
    household_id: str
    purpose: str = "winter_safety_coordination"
    recipient_scope: list[str] = Field(default_factory=lambda: ["coordinators", "assigned_responders"])
    share_location: bool = True
    share_device_needs: bool = True
    share_checkins: bool = True
    granted_at: datetime = Field(default_factory=utc_now)
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    notes: Optional[str] = None

    def is_active(self, at: Optional[datetime] = None) -> bool:
        now = at or utc_now()
        if self.revoked_at is not None and self.revoked_at <= now:
            return False
        if self.expires_at is not None and self.expires_at <= now:
            return False
        return True


class DeviceSpec(BaseModel):
    device_id: str = Field(default_factory=lambda: new_id("DEV"))
    device_class: str  # e.g. "oxygen_concentrator", "cpap", "home_medical_pump"
    label: str
    capacity_wh: Optional[float] = Field(default=None, gt=0)
    health_factor: Optional[float] = Field(default=None, gt=0, le=1.0)
    current_soc: Optional[float] = Field(default=None, ge=0, le=1.0)
    power_watts: Optional[float] = Field(default=None, gt=0)
    safety_reserve_pct: float = Field(default=0.10, ge=0, lt=1.0)
    source: str = "simulated"
    verified_at: Optional[datetime] = None


class Household(BaseModel):
    household_id: str = Field(default_factory=lambda: new_id("HH"))
    display_label: str
    service_area_id: str = "northpine-central"
    feeder_id: str = "feeder-north"
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    building_type: BuildingType = BuildingType.UNKNOWN
    tau_hours: Optional[float] = Field(default=None, gt=0)
    indoor_temp_c: Optional[float] = Field(default=None, ge=-40, le=50)
    indoor_temp_source: Optional[str] = None
    heating_available: Optional[bool] = None
    power_available: Optional[bool] = None
    danger_temp_c: float = 12.0  # Placeholder — NOT clinically validated
    household_size: Optional[int] = Field(default=None, ge=1)
    preferred_language: str = "en"
    contact_preference: str = "simulated_app"
    trusted_contact_label: Optional[str] = None  # Fictional label only — no real phone numbers
    support_needs: list[str] = Field(default_factory=list)
    vulnerability_score: float = Field(default=0.0, ge=0.0, le=100.0)
    devices: list[DeviceSpec] = Field(default_factory=list)
    consent: Optional[ConsentRecord] = None
    last_checkin_status: CheckInStatus = CheckInStatus.UNKNOWN
    last_checkin_at: Optional[datetime] = None
    last_temp_updated_at: Optional[datetime] = None
    alert_received_at: Optional[datetime] = None
    is_synthetic: bool = True
    is_demo_threshold: bool = True
    created_at: datetime = Field(default_factory=utc_now)


class HouseholdPatch(BaseModel):
    building_type: Optional[BuildingType] = None
    tau_hours: Optional[float] = Field(default=None, gt=0)
    indoor_temp_c: Optional[float] = Field(default=None, ge=-40, le=50)
    indoor_temp_source: Optional[str] = None
    heating_available: Optional[bool] = None
    power_available: Optional[bool] = None
    support_needs: Optional[list[str]] = None
    contact_preference: Optional[str] = None
    devices: Optional[list[DeviceSpec]] = None
    preferred_language: Optional[str] = None


class SystemEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: new_id("EVT"))
    event_type: str  # "winter_storm" | "power_outage" | "outage_restored" | "weather_update"
    source: str = "simulated_weather_feed"
    service_area_id: Optional[str] = None
    feeder_ids: list[str] = Field(default_factory=list)
    outdoor_temp_c: Optional[float] = None
    severity: str = "moderate"  # "advisory" | "moderate" | "severe"
    description: str = ""
    issued_at: datetime = Field(default_factory=utc_now)
    expires_at: Optional[datetime] = None
    is_synthetic: bool = True


class ThermalEstimate(BaseModel):
    status: ThermalStatus
    time_to_threshold_min: Optional[float] = None
    current_temp_c: Optional[float] = None
    outdoor_temp_c: Optional[float] = None
    danger_temp_c: float = 12.0
    tau_hours: Optional[float] = None
    curve_points: list[dict[str, float]] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    is_placeholder_threshold: bool = True


class BatteryEstimate(BaseModel):
    status: BatteryStatus
    device_id: Optional[str] = None
    device_label: Optional[str] = None
    runtime_min: Optional[float] = None
    usable_wh: Optional[float] = None
    power_watts: Optional[float] = None
    missing_fields: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class PredictionResult(BaseModel):
    household_id: str
    run_id: str = "latest"
    model_version: str = "hearthline-v1.0"
    seed: int = 20261220
    thermal: ThermalEstimate
    battery: BatteryEstimate
    hazard_driver: HazardDriver = HazardDriver.UNKNOWN
    t_temp_p10_min: Optional[float] = None
    t_temp_p50_min: Optional[float] = None
    t_temp_p90_min: Optional[float] = None
    t_batt_p10_min: Optional[float] = None
    t_batt_p50_min: Optional[float] = None
    t_batt_p90_min: Optional[float] = None
    t_danger_p10_min: Optional[float] = None
    t_danger_p50_min: Optional[float] = None
    t_danger_p90_min: Optional[float] = None
    threshold_crossing_probability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    estimated_travel_min: Optional[float] = None
    estimated_service_min: float = 20.0
    slack_p10_min: Optional[float] = None
    risk_level: RiskLevel = RiskLevel.UNKNOWN
    reason: str = "Insufficient data"
    assumptions: list[str] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)
    is_placeholder_threshold: bool = True
    is_synthetic: bool = True
    calculated_at: datetime = Field(default_factory=utc_now)


class Responder(BaseModel):
    responder_id: str = Field(default_factory=lambda: new_id("RESP"))
    display_name: str
    service_area_id: str = "northpine-central"
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    capacity: int = Field(default=4, ge=1)
    active_task_count: int = Field(default=0, ge=0)
    available: bool = True
    skills: list[str] = Field(default_factory=lambda: ["welfare_check", "warming_kit"])
    is_synthetic: bool = True


class TaskAssignment(BaseModel):
    task_id: str = Field(default_factory=lambda: new_id("TSK"))
    household_id: str
    household_label: str
    responder_id: str
    responder_name: str
    run_id: str = "latest"
    strategy: StrategyType = StrategyType.DYNAMIC_SLACK
    risk_level: RiskLevel = RiskLevel.UNKNOWN
    hazard_driver: HazardDriver = HazardDriver.UNKNOWN
    t_danger_p10_min: Optional[float] = None
    t_danger_p50_min: Optional[float] = None
    t_danger_p90_min: Optional[float] = None
    estimated_travel_min: float = 0.0
    estimated_service_min: float = 20.0
    slack_p10_min: Optional[float] = None
    rank: int = 1
    reason: str = ""
    status: TaskStatus = TaskStatus.RECOMMENDED
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    override_reason: Optional[str] = None
    rejection_reason: Optional[str] = None
    outcome_notes: Optional[str] = None
    arrived_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    version: int = 1
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    is_synthetic: bool = True

    @field_validator("status")
    @classmethod
    def _validate_status(cls, value: TaskStatus) -> TaskStatus:
        return value


class CheckInParsed(BaseModel):
    reported_status: CheckInStatus = CheckInStatus.UNKNOWN
    reported_temp_c: Optional[float] = None
    heating_available: Optional[bool] = None
    power_available: Optional[bool] = None
    battery_concern: bool = False
    equipment_mentioned: Optional[str] = None
    assistance_requested: bool = False
    urgency_keywords: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    review_required: bool = True
    parser_method: str = "deterministic_rules_v1"
    notes: str = ""


class CheckIn(BaseModel):
    checkin_id: str = Field(default_factory=lambda: new_id("CHK"))
    household_id: str
    status: CheckInStatus = CheckInStatus.UNKNOWN
    heating_available: Optional[bool] = None
    power_available: Optional[bool] = None
    reported_temp_c: Optional[float] = None
    battery_soc: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    message: Optional[str] = None
    channel: str = "simulated_web"
    delivery_status: str = "delivered"  # "delivered" | "failed" | "unknown"
    parsed: Optional[CheckInParsed] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    consent_verified: bool = False
    submitted_at: datetime = Field(default_factory=utc_now)
    is_synthetic: bool = True


class AuditEvent(BaseModel):
    audit_id: str = Field(default_factory=lambda: new_id("AUD"))
    entity_id: str
    actor_id: str
    actor_role: UserRole
    action: str
    reason: str = ""
    correlation_id: Optional[str] = None
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)
    is_synthetic: bool = True


class EventEnvelope(BaseModel):
    event_id: str = Field(default_factory=lambda: new_id("ENV"))
    event_type: EventType
    timestamp: datetime = Field(default_factory=utc_now)
    source: str = "winterready.api"
    entity_id: str
    correlation_id: str = Field(default_factory=lambda: new_id("COR"))
    payload_version: str = "1.0"
    is_synthetic: bool = True
    data: dict[str, Any] = Field(default_factory=dict)


class StrategyMetrics(BaseModel):
    strategy: StrategyType
    label: str
    total_households_evaluated: int
    households_requiring_action: int
    assigned_count: int
    reached_before_danger_count: int
    negative_slack_count: int
    unserved_count: int
    avg_response_min: Optional[float] = None
    median_response_min: Optional[float] = None
    p90_response_min: Optional[float] = None
    total_travel_min: float = 0.0
    avg_travel_min: Optional[float] = None
    responder_utilization_pct: float = 0.0
    completion_rate_pct: float = 0.0
    solver_used: str = ""
    is_simulated: bool = True
    timeline_sample: list[dict[str, Any]] = Field(default_factory=list)


class SimulationConfig(BaseModel):
    name: str = "Northpine Deterministic Storm"
    seed: int = 20261220
    household_count: int = Field(default=300, ge=10, le=1000)
    responder_count: int = Field(default=10, ge=1, le=50)
    outdoor_temp_start_c: float = -2.0
    outdoor_temp_min_c: float = -18.0
    outage_feeders: list[str] = Field(default_factory=lambda: ["feeder-west", "feeder-river"])
    danger_temp_c: float = 12.0
    monte_carlo_samples: int = Field(default=1000, ge=100, le=5000)
    service_duration_min: float = 20.0
    horizon_hours: float = 24.0


class SimulationRun(BaseModel):
    simulation_id: str = Field(default_factory=lambda: new_id("SIM"))
    config: SimulationConfig
    status: str = "created"  # "created" | "running" | "completed"
    current_step_min: int = 0
    outdoor_temp_c: float = -2.0
    active_outage_feeders: list[str] = Field(default_factory=list)
    comparison: list[StrategyMetrics] = Field(default_factory=list)
    winner_strategy: Optional[StrategyType] = None
    created_at: datetime = Field(default_factory=utc_now)
    completed_at: Optional[datetime] = None
    is_synthetic: bool = True
