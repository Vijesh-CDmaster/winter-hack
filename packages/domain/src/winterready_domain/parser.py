"""Deterministic rule-based resident message parser with strict JSON output.

Safety policy:
- Never replaces physics or triggers autonomous dispatch.
- Ambiguous or high-stakes messages always set ``review_required=True``.
- Never fabricates temperatures or battery readings that were not stated.
"""

from __future__ import annotations

import re
from typing import Optional

from winterready_domain.models import CheckInParsed, CheckInStatus

_TEMP_C_PATTERN = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:°\s*c|deg(?:rees?)?\s*c|celsius|\bc)\b", re.IGNORECASE)
_TEMP_GENERIC_PATTERN = re.compile(r"(?:room|house|indoor|inside|temp(?:erature)?)\s*(?:is|at|:)?\s*(-?\d+(?:\.\d+)?)\b", re.IGNORECASE)
_TEMP_F_PATTERN = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:°\s*f|deg(?:rees?)?\s*f|fahrenheit|\bf)\b", re.IGNORECASE)


def _extract_temperature_c(text: str) -> Optional[float]:
    m_c = _TEMP_C_PATTERN.search(text)
    if m_c:
        return round(float(m_c.group(1)), 1)
    m_f = _TEMP_F_PATTERN.search(text)
    if m_f:
        val_f = float(m_f.group(1))
        return round((val_f - 32.0) * 5.0 / 9.0, 1)
    m_g = _TEMP_GENERIC_PATTERN.search(text)
    if m_g:
        val = float(m_g.group(1))
        # Guard against misreading clearly non-indoor numbers
        if -30.0 <= val <= 45.0:
            return round(val, 1)
    return None


def parse_checkin_message(message: str) -> CheckInParsed:
    """Parse free-text resident message deterministically into structured fields."""
    raw = (message or "").strip()
    if not raw:
        return CheckInParsed(
            reported_status=CheckInStatus.UNKNOWN,
            review_required=True,
            confidence=0.0,
            notes="Empty message — silence is never treated as safe.",
        )

    lower = raw.lower()
    keywords: list[str] = []

    power_available: Optional[bool] = None
    if any(p in lower for p in ("power is gone", "no power", "power out", "blackout", "electricity out", "outage", "lost power")):
        power_available = False
        keywords.append("power_out")
    elif any(p in lower for p in ("power is back", "power restored", "have power", "electricity on")):
        power_available = True
        keywords.append("power_on")

    heating_available: Optional[bool] = None
    if any(p in lower for p in ("no heat", "heat is out", "heating off", "furnace stopped", "heater died", "heating failed")):
        heating_available = False
        keywords.append("heating_off")
    elif any(p in lower for p in ("heat is on", "heating works", "warm enough", "heater working")):
        heating_available = True
        keywords.append("heating_on")

    equipment_mentioned: Optional[str] = None
    for term, label in (
        ("oxygen", "oxygen_concentrator"),
        ("cpap", "cpap"),
        ("ventilator", "ventilator"),
        ("nebulizer", "nebulizer"),
        ("pump", "medical_pump"),
        ("dialysis", "dialysis"),
    ):
        if term in lower:
            equipment_mentioned = label
            keywords.append(f"equipment:{term}")
            break

    battery_concern = any(
        p in lower for p in (
            "battery low",
            "battery is low",
            "low battery",
            "battery dying",
            "battery is dying",
            "running out of battery",
            "charge low",
            "battery almost dead",
            "battery dead",
        )
    )
    if battery_concern:
        keywords.append("battery_low")

    cold_mentioned = any(p in lower for p in ("freezing", "very cold", "room is cold", "cold inside", "cold", "shivering"))
    if cold_mentioned:
        keywords.append("cold")

    help_requested = any(
        p in lower for p in ("need help", "help me", "assistance", "urgent", "emergency", "please send", "cannot stay", "can't stay")
    )
    if help_requested:
        keywords.append("help_requested")

    safe_mentioned = any(p in lower for p in ("i'm ok", "im ok", "i am ok", "i am safe", "we are safe", "all good", "doing fine", "i'm fine"))

    reported_temp_c = _extract_temperature_c(raw)
    if reported_temp_c is not None:
        keywords.append(f"temp_c:{reported_temp_c}")

    # Determine status & review requirement conservatively
    high_stakes = bool(equipment_mentioned or battery_concern or help_requested or (reported_temp_c is not None and reported_temp_c <= 14.0))
    if help_requested or (equipment_mentioned and (power_available is False or battery_concern)):
        status = CheckInStatus.NEED_ASSISTANCE
    elif battery_concern:
        status = CheckInStatus.BATTERY_LOW
    elif cold_mentioned or heating_available is False:
        status = CheckInStatus.COLD
    elif safe_mentioned and not high_stakes and power_available is not False and heating_available is not False:
        status = CheckInStatus.SAFE
    else:
        status = CheckInStatus.UNKNOWN

    # Ambiguity or high-stakes ALWAYS requires human coordinator review
    contradictory = safe_mentioned and (cold_mentioned or power_available is False or help_requested or battery_concern)
    review_required = high_stakes or contradictory or status == CheckInStatus.UNKNOWN or (reported_temp_c is None and not safe_mentioned)
    confidence = 0.85 if (keywords and not contradictory) else (0.55 if safe_mentioned else 0.25)

    notes_parts = []
    if high_stakes:
        notes_parts.append("High-stakes indicator detected — requires human coordinator review.")
    if contradictory:
        notes_parts.append("Conflicting safe/concern phrases detected — flagged for manual review.")
    if status == CheckInStatus.UNKNOWN:
        notes_parts.append("Unable to classify unambiguously — keeping status unknown pending review.")
    if not notes_parts:
        notes_parts.append("Parsed via deterministic rule matcher.")

    return CheckInParsed(
        reported_status=status,
        reported_temp_c=reported_temp_c,
        heating_available=heating_available,
        power_available=power_available,
        battery_concern=battery_concern,
        equipment_mentioned=equipment_mentioned,
        assistance_requested=help_requested or status == CheckInStatus.NEED_ASSISTANCE,
        urgency_keywords=keywords,
        confidence=confidence,
        review_required=review_required,
        parser_method="deterministic_rules_v1",
        notes=" ".join(notes_parts),
    )
