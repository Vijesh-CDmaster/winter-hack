"""Unit tests for Hearthline thermal, battery, Monte Carlo, parser, and scheduler engines."""

from __future__ import annotations

import math

import pytest

from winterready_domain.models import (
    BatteryStatus,
    BuildingType,
    CheckInStatus,
    DeviceSpec,
    Household,
    ThermalStatus,
)
from winterready_domain.parser import parse_checkin_message
from winterready_simulation.battery import estimate_battery_runtime
from winterready_simulation.monte_carlo import compute_household_prediction
from winterready_simulation.scheduler import compare_strategies, run_scheduler
from winterready_simulation.synthetic import generate_synthetic_town
from winterready_simulation.thermal import estimate_thermal_cooling, indoor_temp_at_time


def test_thermal_cooling_exact_formula():
    t0, t_out, tau, danger = 20.0, -10.0, 10.0, 12.0
    res = estimate_thermal_cooling(t0, t_out, tau, danger_temp_c=danger, power_available=False, heating_available=False)
    assert res.status == ThermalStatus.OK
    expected_min = tau * math.log((t0 - t_out) / (danger - t_out)) * 60.0
    assert res.time_to_threshold_min == pytest.approx(round(expected_min, 1), abs=0.1)
    assert indoor_temp_at_time(t0, t_out, tau, expected_min / 60.0) == pytest.approx(danger, abs=0.05)


def test_thermal_edge_cases():
    # Already below threshold
    below = estimate_thermal_cooling(10.0, -5.0, 8.0, danger_temp_c=12.0, power_available=False)
    assert below.status == ThermalStatus.ALREADY_BELOW_THRESHOLD
    assert below.time_to_threshold_min == 0.0

    # Unreachable (outdoor warmer than danger threshold)
    unreachable = estimate_thermal_cooling(20.0, 14.0, 8.0, danger_temp_c=12.0, power_available=False)
    assert unreachable.status == ThermalStatus.UNREACHABLE_UNDER_MODEL
    assert unreachable.time_to_threshold_min is None

    # Active heating
    active = estimate_thermal_cooling(20.0, -15.0, 8.0, danger_temp_c=12.0, heating_available=True, power_available=True)
    assert active.status == ThermalStatus.HEATING_ACTIVE
    assert active.time_to_threshold_min is None

    # Missing inputs remain insufficient_data (never guessed)
    missing = estimate_thermal_cooling(None, -10.0, 8.0)
    assert missing.status == ThermalStatus.INSUFFICIENT_DATA
    assert missing.time_to_threshold_min is None


def test_battery_runtime_and_unknowns():
    ok = estimate_battery_runtime(capacity_wh=500.0, health_factor=0.8, current_soc=0.6, power_watts=100.0, safety_reserve_pct=0.1)
    assert ok.status == BatteryStatus.OK
    # usable = 500 * 0.8 * 0.5 = 200 Wh -> 120 min at 100 W
    assert ok.usable_wh == pytest.approx(200.0, abs=0.01)
    assert ok.runtime_min == pytest.approx(120.0, abs=0.1)

    unknown = estimate_battery_runtime(capacity_wh=None, health_factor=0.9, current_soc=0.7, power_watts=80.0)
    assert unknown.status == BatteryStatus.UNKNOWN
    assert unknown.runtime_min is None
    assert "capacity_wh" in unknown.missing_fields

    reserve = estimate_battery_runtime(capacity_wh=500.0, health_factor=1.0, current_soc=0.08, power_watts=50.0, safety_reserve_pct=0.10)
    assert reserve.status == BatteryStatus.RESERVE_REACHED
    assert reserve.runtime_min == 0.0

    # Negative / out-of-range values must never produce a negative runtime.
    for kwargs in (
        {"capacity_wh": -500.0, "health_factor": 0.8, "current_soc": 0.6, "power_watts": 100.0},
        {"capacity_wh": 500.0, "health_factor": -0.8, "current_soc": 0.6, "power_watts": 100.0},
        {"capacity_wh": 500.0, "health_factor": 0.8, "current_soc": 1.5, "power_watts": 100.0},
    ):
        invalid = estimate_battery_runtime(**kwargs)
        assert invalid.status == BatteryStatus.INVALID_INPUT
        assert invalid.runtime_min is None


def test_monte_carlo_reproducible_seed():
    hh = Household(
        household_id="HH-TEST-1",
        display_label="Test Home",
        latitude=44.97,
        longitude=-93.26,
        building_type=BuildingType.POOR_OLDER_DETACHED,
        tau_hours=7.0,
        indoor_temp_c=18.0,
        power_available=False,
        heating_available=False,
        devices=[
            DeviceSpec(
                device_class="oxygen_concentrator",
                label="O2 Demo",
                capacity_wh=400.0,
                health_factor=0.85,
                current_soc=0.5,
                power_watts=100.0,
            )
        ],
    )
    p1 = compute_household_prediction(hh, outdoor_temp_c=-12.0, estimated_travel_min=15.0, seed=42, n_samples=500)
    p2 = compute_household_prediction(hh, outdoor_temp_c=-12.0, estimated_travel_min=15.0, seed=42, n_samples=500)
    assert p1.t_danger_p10_min == p2.t_danger_p10_min
    assert p1.t_danger_p50_min == p2.t_danger_p50_min
    assert p1.t_danger_p90_min == p2.t_danger_p90_min
    assert p1.t_danger_p10_min <= p1.t_danger_p50_min <= p1.t_danger_p90_min


def test_deterministic_checkin_parser():
    parsed = parse_checkin_message("power is gone, the room is cold at 11 C, and my oxygen equipment battery is low")
    assert parsed.power_available is False
    assert parsed.reported_temp_c == 11.0
    assert parsed.equipment_mentioned == "oxygen_concentrator"
    assert parsed.battery_concern is True
    assert parsed.reported_status == CheckInStatus.NEED_ASSISTANCE
    assert parsed.review_required is True

    empty = parse_checkin_message("")
    assert empty.reported_status == CheckInStatus.UNKNOWN
    assert empty.review_required is True


def test_synthetic_town_and_strategy_comparison():
    hhs, resps = generate_synthetic_town(seed=20261220, household_count=120, responder_count=8, active_outage_feeders=["feeder-west", "feeder-river"])
    assert len(hhs) == 120
    assert len(resps) == 8
    assert all(h.is_synthetic for h in hhs)

    preds = {h.household_id: compute_household_prediction(h, outdoor_temp_c=-15.0, estimated_travel_min=12.0, seed=20261220, n_samples=200) for h in hhs}
    tasks, solver = run_scheduler(hhs, preds, resps)
    assert len(tasks) > 0
    assert all(t.status.value == "recommended" for t in tasks)  # Never auto-approved!
    assert solver != ""

    metrics, winner = compare_strategies(hhs, preds, resps)
    assert len(metrics) == 3
    assert winner is not None
