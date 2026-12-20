"""Open-source geographic helpers (Haversine + winter road detour factor).

No paid maps or routing API required. Optionally swappable with OSRM/Valhalla later.
"""

from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def estimate_travel_time_min(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    avg_speed_kmh: float = 28.0,
    detour_factor: float = 1.35,
    dispatch_overhead_min: float = 4.0,
) -> float:
    """Estimate conservative winter responder travel time in minutes."""
    dist_km = haversine_km(lat1, lon1, lat2, lon2) * detour_factor
    speed = max(5.0, avg_speed_kmh)
    return round(dispatch_overhead_min + (dist_km / speed) * 60.0, 2)
