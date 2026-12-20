"""Hearthline Newtonian passive thermal cooling model.

Equation:
    T(t) = T_out + (T_0 - T_out) * exp(-t / tau)
    t*   = tau * ln((T_0 - T_out) / (T_danger - T_out))

Strict edge-case handling — never returns misleading finite values when a threshold
is unreachable under the assumed model or inputs are missing.
"""

from __future__ import annotations

import math
from typing import Optional

from winterready_domain.models import ThermalEstimate, ThermalStatus


def indoor_temp_at_time(t0_c: float, t_out_c: float, tau_hours: float, elapsed_hours: float) -> float:
    """Compute indoor temperature (°C) at ``elapsed_hours`` under passive cooling."""
    if tau_hours <= 0:
        raise ValueError("tau_hours must be strictly positive")
    return t_out_c + (t0_c - t_out_c) * math.exp(-max(0.0, elapsed_hours) / tau_hours)


def estimate_thermal_cooling(
    indoor_temp_c: Optional[float],
    outdoor_temp_c: Optional[float],
    tau_hours: Optional[float],
    danger_temp_c: float = 12.0,
    heating_available: Optional[bool] = None,
    power_available: Optional[bool] = None,
    horizon_hours: float = 24.0,
    curve_steps: int = 12,
) -> ThermalEstimate:
    """Estimate time to modeled danger threshold (in minutes) and cooling trajectory."""
    assumptions = [
        "Single-zone passive Newtonian cooling (no solar gain, wind variation, or internal heat).",
        f"Placeholder danger threshold: {danger_temp_c:.1f} °C (NOT clinically validated).",
    ]

    if indoor_temp_c is None or outdoor_temp_c is None or tau_hours is None or tau_hours <= 0:
        missing = []
        if indoor_temp_c is None:
            missing.append("indoor_temp_c")
        if outdoor_temp_c is None:
            missing.append("outdoor_temp_c")
        if tau_hours is None or tau_hours <= 0:
            missing.append("tau_hours")
        assumptions.append(f"Insufficient inputs: {', '.join(missing)}. Returned status=insufficient_data.")
        return ThermalEstimate(
            status=ThermalStatus.INSUFFICIENT_DATA,
            time_to_threshold_min=None,
            current_temp_c=indoor_temp_c,
            outdoor_temp_c=outdoor_temp_c,
            danger_temp_c=danger_temp_c,
            tau_hours=tau_hours,
            curve_points=[],
            assumptions=assumptions,
        )

    # Active heating AND power prevents passive cooling estimate
    if heating_available is True and power_available is True:
        assumptions.append("Heating and power reported active; passive cooling model paused.")
        curve = [
            {
                "hours": round(i * (horizon_hours / max(1, curve_steps)), 2),
                "temp_c": round(indoor_temp_c, 2),
            }
            for i in range(curve_steps + 1)
        ]
        return ThermalEstimate(
            status=ThermalStatus.HEATING_ACTIVE,
            time_to_threshold_min=None,
            current_temp_c=indoor_temp_c,
            outdoor_temp_c=outdoor_temp_c,
            danger_temp_c=danger_temp_c,
            tau_hours=tau_hours,
            curve_points=curve,
            assumptions=assumptions,
        )

    if heating_available is None or power_available is None:
        assumptions.append("Heating/power availability partially unknown; showing conservative passive-cooling scenario.")

    # Generate cooling trajectory curve
    curve = [
        {
            "hours": round(t := i * (horizon_hours / max(1, curve_steps)), 2),
            "temp_c": round(indoor_temp_at_time(indoor_temp_c, outdoor_temp_c, tau_hours, t), 2),
        }
        for i in range(curve_steps + 1)
    ]

    if indoor_temp_c <= danger_temp_c:
        assumptions.append("Indoor temperature is already at or below the modeled danger threshold.")
        return ThermalEstimate(
            status=ThermalStatus.ALREADY_BELOW_THRESHOLD,
            time_to_threshold_min=0.0,
            current_temp_c=indoor_temp_c,
            outdoor_temp_c=outdoor_temp_c,
            danger_temp_c=danger_temp_c,
            tau_hours=tau_hours,
            curve_points=curve,
            assumptions=assumptions,
        )

    # Check mathematical reachability: passive cooling approaches outdoor_temp_c asymptotically.
    if danger_temp_c <= outdoor_temp_c or indoor_temp_c <= outdoor_temp_c:
        assumptions.append(
            "Danger threshold cannot be reached under passive cooling with current outdoor temperature."
        )
        return ThermalEstimate(
            status=ThermalStatus.UNREACHABLE_UNDER_MODEL,
            time_to_threshold_min=None,
            current_temp_c=indoor_temp_c,
            outdoor_temp_c=outdoor_temp_c,
            danger_temp_c=danger_temp_c,
            tau_hours=tau_hours,
            curve_points=curve,
            assumptions=assumptions,
        )

    t_star_hours = tau_hours * math.log((indoor_temp_c - outdoor_temp_c) / (danger_temp_c - outdoor_temp_c))
    t_star_min = round(max(0.0, t_star_hours * 60.0), 1)
    assumptions.append(f"Assumed thermal time constant tau={tau_hours:.1f} h.")

    return ThermalEstimate(
        status=ThermalStatus.OK,
        time_to_threshold_min=t_star_min,
        current_temp_c=indoor_temp_c,
        outdoor_temp_c=outdoor_temp_c,
        danger_temp_c=danger_temp_c,
        tau_hours=tau_hours,
        curve_points=curve,
        assumptions=assumptions,
    )
