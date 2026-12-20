"""Hearthline medical/essential device battery runtime estimator.

Equation:
    usable_Wh = capacity_Wh * health_factor * max(0, current_soc - safety_reserve_pct)
    runtime_min = (usable_Wh / power_watts) * 60

Unknown inputs ALWAYS remain unknown — never replaced with fabricated defaults.
"""

from __future__ import annotations

from typing import Optional

from winterready_domain.models import BatteryEstimate, BatteryStatus, DeviceSpec


def estimate_battery_runtime(
    capacity_wh: Optional[float],
    health_factor: Optional[float],
    current_soc: Optional[float],
    power_watts: Optional[float],
    safety_reserve_pct: float = 0.10,
    device_id: Optional[str] = None,
    device_label: Optional[str] = None,
) -> BatteryEstimate:
    """Compute battery runtime (minutes) accounting for health and safety reserve."""
    assumptions = [
        f"Linear discharge model with {int(safety_reserve_pct * 100)}% safety reserve.",
        "Excludes cold-temperature derating and inverter losses (reflected in uncertainty bounds).",
    ]

    missing: list[str] = []
    if capacity_wh is None:
        missing.append("capacity_wh")
    if health_factor is None:
        missing.append("health_factor")
    if current_soc is None:
        missing.append("current_soc")
    if power_watts is None:
        missing.append("power_watts")

    if missing:
        assumptions.append(f"Missing device parameters remain unknown: {', '.join(missing)}.")
        return BatteryEstimate(
            status=BatteryStatus.UNKNOWN,
            device_id=device_id,
            device_label=device_label,
            runtime_min=None,
            usable_wh=None,
            power_watts=power_watts,
            missing_fields=missing,
            assumptions=assumptions,
        )

    invalid: list[str] = []
    if capacity_wh is None or capacity_wh <= 0:
        invalid.append("capacity_wh")
    if health_factor is None or health_factor <= 0 or health_factor > 1:
        invalid.append("health_factor")
    if current_soc is None or current_soc < 0 or current_soc > 1:
        invalid.append("current_soc")
    if power_watts is None or power_watts < 0:
        invalid.append("power_watts")
    if safety_reserve_pct < 0 or safety_reserve_pct >= 1:
        invalid.append("safety_reserve_pct")
    if invalid:
        return BatteryEstimate(
            status=BatteryStatus.INVALID_INPUT,
            device_id=device_id,
            device_label=device_label,
            runtime_min=None,
            usable_wh=None,
            power_watts=power_watts,
            missing_fields=[],
            assumptions=assumptions + [f"Invalid device parameters: {', '.join(invalid)}. Runtime stays unknown."],
        )

    if power_watts <= 0:
        return BatteryEstimate(
            status=BatteryStatus.INVALID_LOAD,
            device_id=device_id,
            device_label=device_label,
            runtime_min=None,
            usable_wh=None,
            power_watts=power_watts,
            missing_fields=[],
            assumptions=assumptions + ["Device power draw must be strictly positive."],
        )

    usable_soc = max(0.0, current_soc - safety_reserve_pct)
    usable_wh = round(capacity_wh * health_factor * usable_soc, 2)

    if usable_soc <= 0.0:
        assumptions.append("Current charge is at or below the safety reserve threshold.")
        return BatteryEstimate(
            status=BatteryStatus.RESERVE_REACHED,
            device_id=device_id,
            device_label=device_label,
            runtime_min=0.0,
            usable_wh=0.0,
            power_watts=power_watts,
            missing_fields=[],
            assumptions=assumptions,
        )

    runtime_min = round((usable_wh / power_watts) * 60.0, 1)
    return BatteryEstimate(
        status=BatteryStatus.OK,
        device_id=device_id,
        device_label=device_label,
        runtime_min=runtime_min,
        usable_wh=usable_wh,
        power_watts=power_watts,
        missing_fields=[],
        assumptions=assumptions,
    )


def estimate_household_battery(devices: list[DeviceSpec], power_available: Optional[bool]) -> BatteryEstimate:
    """Return the most urgent (shortest runtime) device estimate for a household."""
    if not devices:
        return BatteryEstimate(
            status=BatteryStatus.NO_DEVICE,
            runtime_min=None,
            assumptions=["No battery-dependent essential device registered for this household."],
        )

    # If mains power is explicitly active, battery is not depleting.
    if power_available is True:
        first = devices[0]
        return BatteryEstimate(
            status=BatteryStatus.NO_DEVICE,
            device_id=first.device_id,
            device_label=first.label,
            runtime_min=None,
            assumptions=["Mains power reported active; battery backup is on standby."],
        )

    estimates = [
        estimate_battery_runtime(
            capacity_wh=d.capacity_wh,
            health_factor=d.health_factor,
            current_soc=d.current_soc,
            power_watts=d.power_watts,
            safety_reserve_pct=d.safety_reserve_pct,
            device_id=d.device_id,
            device_label=d.label,
        )
        for d in devices
    ]

    finite = [e for e in estimates if e.runtime_min is not None]
    if finite:
        return min(finite, key=lambda e: e.runtime_min)  # type: ignore[arg-type,return-value]

    # No finite runtime — surface unknown honestly
    return estimates[0]
