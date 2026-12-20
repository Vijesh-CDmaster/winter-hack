"""Seeded Monte Carlo uncertainty layer & combined Hearthline prediction engine."""

from __future__ import annotations

from typing import Optional

import numpy as np

from winterready_domain.models import (
    BatteryStatus,
    CheckInStatus,
    HazardDriver,
    Household,
    PredictionResult,
    RiskLevel,
    ThermalStatus,
)
from winterready_simulation.battery import estimate_household_battery
from winterready_simulation.thermal import estimate_thermal_cooling


def _percentiles(values: np.ndarray) -> tuple[Optional[float], Optional[float], Optional[float]]:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return None, None, None
    p10, p50, p90 = np.percentile(finite, [10, 50, 90])
    return round(float(p10), 1), round(float(p50), 1), round(float(p90), 1)


def _classify_risk(
    t_danger_p10: Optional[float],
    slack_p10: Optional[float],
    has_unknown_critical: bool,
    checkin_status: CheckInStatus,
) -> RiskLevel:
    if checkin_status == CheckInStatus.NEED_ASSISTANCE and (t_danger_p10 is None or t_danger_p10 <= 240):
        return RiskLevel.CRITICAL
    if t_danger_p10 is None:
        return RiskLevel.UNKNOWN if has_unknown_critical else RiskLevel.STABLE
    if t_danger_p10 <= 90 or (slack_p10 is not None and slack_p10 < 0):
        return RiskLevel.CRITICAL
    if t_danger_p10 <= 210 or (slack_p10 is not None and slack_p10 < 60):
        return RiskLevel.URGENT
    if t_danger_p10 <= 420:
        return RiskLevel.WATCH
    return RiskLevel.STABLE


def compute_household_prediction(
    household: Household,
    outdoor_temp_c: float,
    estimated_travel_min: Optional[float] = None,
    estimated_service_min: float = 20.0,
    seed: int = 20261220,
    n_samples: int = 1000,
    horizon_hours: float = 24.0,
    run_id: str = "latest",
) -> PredictionResult:
    """Run deterministic thermal + battery + seeded Monte Carlo P10/P50/P90 prediction."""
    # Derive a household-specific reproducible seed from the run seed + household ID
    hh_offset = sum(ord(ch) for ch in household.household_id) * 31
    rng = np.random.default_rng(seed + hh_offset)

    thermal = estimate_thermal_cooling(
        indoor_temp_c=household.indoor_temp_c,
        outdoor_temp_c=outdoor_temp_c,
        tau_hours=household.tau_hours,
        danger_temp_c=household.danger_temp_c,
        heating_available=household.heating_available,
        power_available=household.power_available,
        horizon_hours=horizon_hours,
    )
    battery = estimate_household_battery(household.devices, household.power_available)

    unknown_fields: list[str] = []
    if household.indoor_temp_c is None:
        unknown_fields.append("indoor_temp_c")
    if household.tau_hours is None:
        unknown_fields.append("tau_hours")
    if household.power_available is None:
        unknown_fields.append("power_available")
    if household.heating_available is None:
        unknown_fields.append("heating_available")
    if battery.missing_fields:
        unknown_fields.extend([f"battery.{f}" for f in battery.missing_fields])

    # Vectorized Monte Carlo arrays (minutes; +inf represents not reached under that draw)
    t_temp_draws = np.full(n_samples, np.inf, dtype=float)
    if thermal.status == ThermalStatus.ALREADY_BELOW_THRESHOLD:
        t_temp_draws.fill(0.0)
    elif thermal.status == ThermalStatus.OK and household.indoor_temp_c is not None and household.tau_hours is not None:
        tau_samples = np.clip(rng.normal(household.tau_hours, household.tau_hours * 0.20, n_samples), 1.0, None)
        tout_samples = rng.normal(outdoor_temp_c, 1.5, n_samples)
        t0_samples = rng.normal(household.indoor_temp_c, 0.5, n_samples)
        reachable = (household.danger_temp_c > tout_samples) & (t0_samples > tout_samples)
        already = t0_samples <= household.danger_temp_c
        t_temp_draws[already] = 0.0
        valid = reachable & (~already)
        if np.any(valid):
            ratio = (t0_samples[valid] - tout_samples[valid]) / (household.danger_temp_c - tout_samples[valid])
            t_temp_draws[valid] = np.maximum(0.0, tau_samples[valid] * np.log(ratio) * 60.0)

    t_batt_draws = np.full(n_samples, np.inf, dtype=float)
    if battery.status == BatteryStatus.RESERVE_REACHED:
        t_batt_draws.fill(0.0)
    elif battery.status == BatteryStatus.OK and household.devices and household.power_available is not True:
        # Take minimum across devices with complete specs
        for d in household.devices:
            if None in (d.capacity_wh, d.health_factor, d.current_soc, d.power_watts):
                continue
            health_s = np.clip(rng.normal(d.health_factor, 0.08, n_samples), 0.30, 1.0)
            load_s = np.clip(rng.normal(d.power_watts, d.power_watts * 0.12, n_samples), 1.0, None)
            usable_soc = max(0.0, d.current_soc - d.safety_reserve_pct)
            dev_min = (d.capacity_wh * health_s * usable_soc / load_s) * 60.0
            t_batt_draws = np.minimum(t_batt_draws, dev_min)

    t_danger_draws = np.minimum(t_temp_draws, t_batt_draws)

    t_temp_p10, t_temp_p50, t_temp_p90 = _percentiles(t_temp_draws)
    t_batt_p10, t_batt_p50, t_batt_p90 = _percentiles(t_batt_draws)
    t_danger_p10, t_danger_p50, t_danger_p90 = _percentiles(t_danger_draws)

    crossing_prob: Optional[float] = None
    if thermal.status in (ThermalStatus.OK, ThermalStatus.ALREADY_BELOW_THRESHOLD) or battery.status in (
        BatteryStatus.OK,
        BatteryStatus.RESERVE_REACHED,
    ):
        crossing_prob = round(float(np.mean(t_danger_draws <= horizon_hours * 60.0)), 3)

    # Determine dominant hazard driver using comparable minute units
    if t_temp_p10 is not None and t_batt_p10 is not None:
        if abs(t_temp_p10 - t_batt_p10) <= 15.0:
            driver = HazardDriver.BOTH
        elif t_batt_p10 < t_temp_p10:
            driver = HazardDriver.BATTERY
        else:
            driver = HazardDriver.THERMAL
    elif t_batt_p10 is not None:
        driver = HazardDriver.BATTERY
    elif t_temp_p10 is not None:
        driver = HazardDriver.THERMAL
    elif thermal.status == ThermalStatus.HEATING_ACTIVE and battery.status == BatteryStatus.NO_DEVICE:
        driver = HazardDriver.NONE
    else:
        driver = HazardDriver.UNKNOWN

    # Compute P10 slack against travel + service time
    slack_p10: Optional[float] = None
    if t_danger_p10 is not None and estimated_travel_min is not None:
        slack_p10 = round(t_danger_p10 - estimated_travel_min - estimated_service_min, 1)

    has_unknown_critical = (
        thermal.status == ThermalStatus.INSUFFICIENT_DATA
        or battery.status == BatteryStatus.UNKNOWN
        or household.last_checkin_status == CheckInStatus.UNKNOWN
    )
    risk = _classify_risk(t_danger_p10, slack_p10, has_unknown_critical, household.last_checkin_status)

    # Build human-readable one-line explanation
    if driver == HazardDriver.BATTERY and t_batt_p10 is not None:
        dev_name = battery.device_label or "Essential device battery"
        reason = f"{dev_name} P10 runtime {t_batt_p10:.0f}m"
    elif driver == HazardDriver.THERMAL and t_temp_p10 is not None:
        reason = f"Indoor cooling reaches {household.danger_temp_c:.0f}°C in ~{t_temp_p10:.0f}m (P10)"
    elif driver == HazardDriver.BOTH and t_danger_p10 is not None:
        reason = f"Thermal & battery converge near {t_danger_p10:.0f}m (P10)"
    elif risk == RiskLevel.UNKNOWN:
        reason = f"Unknown/missing data ({', '.join(unknown_fields[:2]) or 'no check-in'}) — silence ≠ safety"
    else:
        reason = "Heating active; no immediate passive-cooling hazard modeled"

    if slack_p10 is not None and slack_p10 < 0:
        reason = f"Negative slack ({slack_p10:.0f}m): {reason}"

    assumptions = [
        f"Monte Carlo N={n_samples}, seed={seed} (reproducible).",
        "tau ±20% normal, T_out σ=1.5°C, battery health σ=0.08, load ±12%.",
        f"Placeholder threshold {household.danger_temp_c:.1f}°C — NOT clinically validated.",
        "Simulated demonstration data only; human approval required for dispatch.",
    ] + list(dict.fromkeys(thermal.assumptions + battery.assumptions))

    return PredictionResult(
        household_id=household.household_id,
        run_id=run_id,
        model_version="hearthline-v1.0",
        seed=seed,
        thermal=thermal,
        battery=battery,
        hazard_driver=driver,
        t_temp_p10_min=t_temp_p10,
        t_temp_p50_min=t_temp_p50,
        t_temp_p90_min=t_temp_p90,
        t_batt_p10_min=t_batt_p10,
        t_batt_p50_min=t_batt_p50,
        t_batt_p90_min=t_batt_p90,
        t_danger_p10_min=t_danger_p10,
        t_danger_p50_min=t_danger_p50,
        t_danger_p90_min=t_danger_p90,
        threshold_crossing_probability=crossing_prob,
        estimated_travel_min=estimated_travel_min,
        estimated_service_min=estimated_service_min,
        slack_p10_min=slack_p10,
        risk_level=risk,
        reason=reason,
        assumptions=assumptions,
        unknown_fields=unknown_fields,
        is_placeholder_threshold=True,
        is_synthetic=household.is_synthetic,
    )
