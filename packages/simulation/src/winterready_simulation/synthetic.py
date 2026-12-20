"""Deterministic synthetic town generator: Northpine Demo District (fictional).

Produces ~300 synthetic households and 10 synthetic responders with varied building
archetypes, medical-device batteries, consent records, and deliberate unknown-data cases
so safety guardrails ("Unknown", "Silence != Safety") are demonstrably exercised.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np

from winterready_domain.models import (
    BuildingType,
    CheckInStatus,
    ConsentRecord,
    DeviceSpec,
    Household,
    Responder,
)

# Fictional town center (Northpine Demo District)
CENTER_LAT = 44.9778
CENTER_LON = -93.2650

FEEDERS = ["feeder-west", "feeder-river", "feeder-north", "feeder-east"]
AREAS = ["northpine-west", "northpine-river", "northpine-central", "northpine-east"]

TAU_RANGES: dict[BuildingType, tuple[float, float]] = {
    BuildingType.POOR_OLDER_DETACHED: (5.5, 9.5),
    BuildingType.OLDER_TOWNHOUSE: (9.0, 14.0),
    BuildingType.MID_APARTMENT: (14.0, 21.0),
    BuildingType.MODERN_INSULATED: (18.0, 28.0),
}

DEVICE_TEMPLATES = [
    ("oxygen_concentrator", "Oxygen Concentrator (Sample)", 540.0, 110.0),
    ("cpap", "CPAP Battery Backup (Sample)", 260.0, 42.0),
    ("home_medical_pump", "Infusion Pump Backup (Sample)", 190.0, 22.0),
]


def storm_outdoor_temp_c(
    elapsed_min: int,
    start_c: float = -2.0,
    min_c: float = -18.0,
    duration_min: int = 360,
) -> float:
    """Smooth deterministic storm cooling curve from start_c down to min_c."""
    if elapsed_min <= 0:
        return start_c
    progress = min(1.0, elapsed_min / max(1, duration_min))
    # Smoothstep drop
    eased = progress * progress * (3.0 - 2.0 * progress)
    return round(start_c + (min_c - start_c) * eased, 1)


def generate_synthetic_town(
    seed: int = 20261220,
    household_count: int = 300,
    responder_count: int = 10,
    active_outage_feeders: list[str] | None = None,
) -> tuple[list[Household], list[Responder]]:
    """Generate a reproducible fictional town of households and responders."""
    rng = np.random.default_rng(seed)
    outage_set = set(active_outage_feeders or [])
    base_time = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)

    households: list[Household] = []
    building_choices = [
        BuildingType.POOR_OLDER_DETACHED,
        BuildingType.OLDER_TOWNHOUSE,
        BuildingType.MID_APARTMENT,
        BuildingType.MODERN_INSULATED,
    ]
    building_probs = [0.24, 0.28, 0.26, 0.22]

    for idx in range(1, household_count + 1):
        feeder_idx = (idx - 1) % len(FEEDERS)
        feeder_id = FEEDERS[feeder_idx]
        area_id = AREAS[feeder_idx]

        # Spatial clustering by feeder quadrant
        quad_offsets = {
            "feeder-west": (-0.018, -0.028),
            "feeder-river": (0.016, -0.022),
            "feeder-north": (0.022, 0.020),
            "feeder-east": (-0.014, 0.026),
        }
        dlat_base, dlon_base = quad_offsets[feeder_id]
        lat = round(CENTER_LAT + dlat_base + float(rng.normal(0.0, 0.0085)), 5)
        lon = round(CENTER_LON + dlon_base + float(rng.normal(0.0, 0.0105)), 5)

        btype: BuildingType = building_choices[int(rng.choice(len(building_choices), p=building_probs))]
        tau_lo, tau_hi = TAU_RANGES[btype]
        tau: float | None = round(float(rng.uniform(tau_lo, tau_hi)), 1)

        # Deliberately leave ~7% of households with unknown indoor temp or tau
        unknown_roll = float(rng.random())
        indoor_temp: float | None = round(float(rng.uniform(14.5, 21.5)), 1)
        temp_source: str | None = "simulated_sensor"
        if unknown_roll < 0.04:
            indoor_temp = None
            temp_source = None
        elif unknown_roll < 0.07:
            tau = None

        power_on = feeder_id not in outage_set
        heat_on = power_on if rng.random() > 0.06 else False

        # Devices (~22% have sample battery-powered medical equipment)
        devices: list[DeviceSpec] = []
        support_needs: list[str] = []
        vuln_score = float(rng.uniform(10.0, 45.0))
        if rng.random() < 0.22:
            d_class, d_label, cap_wh, watts = DEVICE_TEMPLATES[int(rng.integers(0, len(DEVICE_TEMPLATES)))]
            # Deliberately leave ~10% of device specs incomplete to test Unknown rendering
            incomplete = rng.random() < 0.10
            devices.append(
                DeviceSpec(
                    device_id=f"DEV-{idx:04d}",
                    device_class=d_class,
                    label=d_label,
                    capacity_wh=None if incomplete else round(cap_wh * float(rng.uniform(0.7, 1.15)), 0),
                    health_factor=round(float(rng.uniform(0.68, 0.98)), 2),
                    current_soc=round(float(rng.uniform(0.22, 0.95)), 2),
                    power_watts=watts,
                    safety_reserve_pct=0.10,
                    source="simulated_sample_spec",
                )
            )
            support_needs.append("powered_medical_device")
            vuln_score += 32.0

        if btype == BuildingType.POOR_OLDER_DETACHED:
            vuln_score += 18.0
            support_needs.append("heating_check")
        if rng.random() < 0.20:
            support_needs.append("mobility_assistance")
            vuln_score += 15.0

        vuln_score = round(min(100.0, vuln_score), 1)

        # Check-in status: ~30% silent/unknown initially (silence != safety)
        c_roll = float(rng.random())
        if c_roll < 0.30:
            checkin = CheckInStatus.UNKNOWN
            checkin_at = None
        elif c_roll < 0.78:
            checkin = CheckInStatus.SAFE
            checkin_at = base_time - timedelta(minutes=int(rng.integers(15, 180)))
        elif c_roll < 0.92:
            checkin = CheckInStatus.COLD
            checkin_at = base_time - timedelta(minutes=int(rng.integers(5, 90)))
        else:
            checkin = CheckInStatus.NEED_ASSISTANCE
            checkin_at = base_time - timedelta(minutes=int(rng.integers(5, 60)))

        # Arrival order timestamp for FCFS baseline
        alert_at = base_time - timedelta(minutes=int(rng.integers(0, 240)))

        hh_id = f"HH-{idx:04d}"
        consent = ConsentRecord(
            consent_id=f"CNS-{idx:04d}",
            household_id=hh_id,
            purpose="winter_safety_coordination_demo",
            recipient_scope=["coordinators", "assigned_responders"],
            share_location=True,
            share_device_needs=True,
            share_checkins=True,
            granted_at=base_time - timedelta(days=int(rng.integers(2, 60))),
            expires_at=base_time + timedelta(days=120),
            notes="Synthetic demo consent record",
        )

        households.append(
            Household(
                household_id=hh_id,
                display_label=f"Northpine Home #{idx:03d}",
                service_area_id=area_id,
                feeder_id=feeder_id,
                latitude=lat,
                longitude=lon,
                building_type=btype,
                tau_hours=tau,
                indoor_temp_c=indoor_temp,
                indoor_temp_source=temp_source,
                heating_available=heat_on,
                power_available=power_on,
                danger_temp_c=12.0,
                household_size=int(rng.integers(1, 5)),
                preferred_language="en",
                contact_preference="simulated_app",
                trusted_contact_label=f"Demo Family Contact #{idx:03d}",
                support_needs=support_needs,
                vulnerability_score=vuln_score,
                devices=devices,
                consent=consent,
                last_checkin_status=checkin,
                last_checkin_at=checkin_at,
                last_temp_updated_at=base_time - timedelta(minutes=int(rng.integers(2, 60))) if indoor_temp is not None else None,
                alert_received_at=alert_at,
                is_synthetic=True,
                is_demo_threshold=True,
            )
        )

    # Generate synthetic responders evenly around the town
    skill_sets = [
        ["welfare_check", "warming_kit", "battery_swap"],
        ["welfare_check", "warming_kit"],
        ["welfare_check", "battery_swap", "accessible_transport"],
    ]
    responders: list[Responder] = []
    for r_idx in range(1, responder_count + 1):
        angle = (2.0 * np.pi * (r_idx - 1)) / max(1, responder_count)
        radius_lat = 0.015 if r_idx % 2 == 0 else 0.025
        radius_lon = 0.020 if r_idx % 2 == 0 else 0.032
        responders.append(
            Responder(
                responder_id=f"RESP-{r_idx:02d}",
                display_name=f"Unit {r_idx:02d} (Simulated)",
                service_area_id=AREAS[(r_idx - 1) % len(AREAS)],
                latitude=round(CENTER_LAT + radius_lat * float(np.sin(angle)), 5),
                longitude=round(CENTER_LON + radius_lon * float(np.cos(angle)), 5),
                capacity=4,
                active_task_count=0,
                available=True,
                skills=skill_sets[(r_idx - 1) % len(skill_sets)],
                is_synthetic=True,
            )
        )

    return households, responders
