# SPDX-License-Identifier: MIT
"""Vedic Panchangam calculation core (pure Python + Skyfield DE421, zero MCP dependency)."""
from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from .ephemeris import (
    DISCLAIMER,
    NAKSHATRAS,
    ayanamsa_degrees,
    body_tropical_longitude,
    find_transition_time,
    get_ephemeris,
    parse_utc_datetime,
    sunrise_sunset_utc,
    utc_to_skyfield_time,
)

TITHIS = (
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami",
    "Shashthi", "Saptami", "Ashtami", "Navami", "Dashami",
    "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi", "Purnima",
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami",
    "Shashthi", "Saptami", "Ashtami", "Navami", "Dashami",
    "Ekadashi", "Dwadashi", "Trayodashi", "Chaturdashi", "Amavasya",
)
YOGAS = (
    "Vishkambha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda", "Sukarma", "Dhriti", "Shula",
    "Ganda", "Vriddhi", "Dhruva", "Vyaghata", "Harshana", "Vajra", "Siddhi", "Vyatipata", "Variyana",
    "Parigha", "Shiva", "Siddha", "Sadhya", "Shubha", "Shukla", "Brahma", "Indra", "Vaidhriti",
)
MOVABLE_KARANAS = ("Bava", "Balava", "Kaulava", "Taitila", "Garija", "Vanija", "Vishti (Bhadra)")
VARAS = ("Monday (Somavara)", "Tuesday (Mangalavara)", "Wednesday (Budhavara)", "Thursday (Guruvara)",
         "Friday (Shukravara)", "Saturday (Shanivara)", "Sunday (Ravivara)")
# Octant index (1..8 of daytime) indexed by Python weekday() Mon=0..Sun=6
RAHU_KAAL_OCTANT = (2, 7, 5, 6, 4, 3, 8)
YAMAGANDA_OCTANT = (4, 3, 2, 1, 7, 6, 5)
GULIKA_OCTANT = (6, 5, 4, 3, 2, 1, 7)

# Chaldean order for Hora rulers
HORA_ORDER = ("Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter", "Mars")
WEEKDAY_RULER = ("Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Sun")

CHOGHADIYA_ORDER = ("Udveg", "Chal", "Labh", "Amrit", "Kaal", "Shubh", "Rog")
CHOGHADIYA_DAY_START = (3, 6, 1, 4, 2, 5, 0)    # Mon..Sun starting index
CHOGHADIYA_QUALITY = {
    "Amrit": "Best", "Shubh": "Good", "Labh": "Gain",
    "Chal": "Neutral", "Udveg": "Avoid", "Kaal": "Avoid", "Rog": "Avoid",
}


def _karana_name(idx_0: int) -> str:
    # 0..59 half-tithis
    if idx_0 == 0:
        return "Kimstughna"
    if 1 <= idx_0 <= 56:
        return MOVABLE_KARANAS[(idx_0 - 1) % 7]
    return ("Shakuni", "Chatushpada", "Naga")[idx_0 - 57]


def _angles_at(dt_utc: _dt.datetime, ayanamsa: str = "lahiri") -> Dict[str, float]:
    ts, eph = get_ephemeris()
    t = utc_to_skyfield_time(ts, dt_utc)
    ayan = ayanamsa_degrees(float(t.ut1), ayanamsa)
    sun_trop = body_tropical_longitude(ts, eph, dt_utc, "sun")
    moon_trop = body_tropical_longitude(ts, eph, dt_utc, "moon")
    sun_sid = (sun_trop - ayan) % 360.0
    moon_sid = (moon_trop - ayan) % 360.0
    return {"sun_trop": sun_trop, "moon_trop": moon_trop, "sun_sid": sun_sid, "moon_sid": moon_sid, "ayan": ayan}


def _fmt_local(dt_utc: Optional[_dt.datetime], tz: ZoneInfo) -> Optional[str]:
    if dt_utc is None:
        return None
    return dt_utc.astimezone(tz).strftime("%Y-%m-%d %H:%M %Z")


def daily_panchang(
    date: Optional[str] = None,
    lat: float = 13.0827,
    lon: float = 80.2707,
    timezone: str = "Asia/Kolkata",
    ayanamsa: str = "lahiri",
) -> Dict[str, Any]:
    """Compute the 5 limbs of Panchangam plus sunrise/sunset, Rahu Kaal, Yamaganda, Gulika, and Abhijit."""
    tz = ZoneInfo(timezone.strip() if timezone else "UTC")
    if date:
        utc_ref, _ = parse_utc_datetime(date, "06:00", timezone)
        local_date = _dt.date.fromisoformat(date.strip())
    else:
        now_local = _dt.datetime.now(tz)
        local_date = now_local.date()
        utc_ref = now_local.astimezone(_dt.timezone.utc)

    rise_utc, set_utc = sunrise_sunset_utc(local_date, lat, lon)
    eval_utc = rise_utc or utc_ref
    ang = _angles_at(eval_utc, ayanamsa)

    diff = (ang["moon_trop"] - ang["sun_trop"]) % 360.0
    tithi_idx = int(diff // 12.0) % 30
    nak_idx = int(ang["moon_sid"] // (360.0 / 27.0)) % 27
    yoga_idx = int(((ang["sun_sid"] + ang["moon_sid"]) % 360.0) // (360.0 / 27.0)) % 27
    kar_idx = int(diff // 6.0) % 60

    tithi_end = find_transition_time(eval_utc, lambda d: int(((_angles_at(d, ayanamsa)["moon_trop"] - _angles_at(d, ayanamsa)["sun_trop"]) % 360.0) // 12.0) % 30)
    nak_end = find_transition_time(eval_utc, lambda d: int(_angles_at(d, ayanamsa)["moon_sid"] // (360.0 / 27.0)) % 27)
    yoga_end = find_transition_time(eval_utc, lambda d: int(((_angles_at(d, ayanamsa)["sun_sid"] + _angles_at(d, ayanamsa)["moon_sid"]) % 360.0) // (360.0 / 27.0)) % 27)
    kar_end = find_transition_time(eval_utc, lambda d: int(((_angles_at(d, ayanamsa)["moon_trop"] - _angles_at(d, ayanamsa)["sun_trop"]) % 360.0) // 6.0) % 60)

    wd = local_date.weekday()
    windows = {}
    if rise_utc and set_utc:
        span = (set_utc - rise_utc) / 8.0
        for label, table in (("rahu_kaal", RAHU_KAAL_OCTANT), ("yamaganda", YAMAGANDA_OCTANT), ("gulika_kaal", GULIKA_OCTANT)):
            k = table[wd] - 1
            ws = rise_utc + span * k
            we = ws + span
            windows[label] = f"{ws.astimezone(tz).strftime('%H:%M')}–{we.astimezone(tz).strftime('%H:%M')}"
        # Abhijit Muhurat = 8th of 15 daytime muhurtas (centered on local solar noon)
        muh = (set_utc - rise_utc) / 15.0
        ab_s = rise_utc + muh * 7
        ab_e = ab_s + muh
        windows["abhijit_muhurat"] = f"{ab_s.astimezone(tz).strftime('%H:%M')}–{ab_e.astimezone(tz).strftime('%H:%M')}"

    return {
        "date": local_date.isoformat(),
        "timezone": timezone,
        "lat": lat,
        "lon": lon,
        "sunrise": _fmt_local(rise_utc, tz),
        "sunset": _fmt_local(set_utc, tz),
        "ayanamsa_deg": round(ang["ayan"], 4),
        "five_limbs": {
            "vara": VARAS[wd],
            "tithi": {"name": TITHIS[tithi_idx], "paksha": "Shukla" if tithi_idx < 15 else "Krishna", "number": (tithi_idx % 15) + 1, "ends": _fmt_local(tithi_end, tz)},
            "nakshatra": {"name": NAKSHATRAS[nak_idx], "number": nak_idx + 1, "ends": _fmt_local(nak_end, tz)},
            "yoga": {"name": YOGAS[yoga_idx], "number": yoga_idx + 1, "ends": _fmt_local(yoga_end, tz)},
            "karana": {"name": _karana_name(kar_idx), "ends": _fmt_local(kar_end, tz)},
        },
        "windows": windows,
        "derivation": {
            "sun_moon_elongation_deg": round(diff, 2),
            "tithi_formula": f"{round(diff, 2)}° / 12° = {tithi_idx + 1}",
            "moon_sidereal_deg": round(ang["moon_sid"], 2),
            "nakshatra_formula": f"{round(ang['moon_sid'], 2)}° / 13.333° = {nak_idx + 1}",
        },
        "disclaimer": DISCLAIMER,
    }


def choghadiya_and_hora(
    date: Optional[str] = None,
    lat: float = 13.0827,
    lon: float = 80.2707,
    timezone: str = "Asia/Kolkata",
) -> Dict[str, Any]:
    """Compute daytime 8 Choghadiya slots and first 12 daytime planetary Horas."""
    tz = ZoneInfo(timezone.strip() if timezone else "UTC")
    local_date = _dt.date.fromisoformat(date.strip()) if date else _dt.datetime.now(tz).date()
    rise_utc, set_utc = sunrise_sunset_utc(local_date, lat, lon)
    if not rise_utc or not set_utc:
        return {"error": "[INPUT_FIXABLE] Polar location without sunrise/sunset on this date."}

    wd = local_date.weekday()
    ch_span = (set_utc - rise_utc) / 8.0
    start_idx = CHOGHADIYA_DAY_START[wd]
    choghadiyas: List[Dict[str, str]] = []
    for i in range(8):
        name = CHOGHADIYA_ORDER[(start_idx + i) % 7]
        s = rise_utc + ch_span * i
        e = s + ch_span
        choghadiyas.append({
            "slot": i + 1,
            "name": name,
            "quality": CHOGHADIYA_QUALITY[name],
            "window": f"{s.astimezone(tz).strftime('%H:%M')}–{e.astimezone(tz).strftime('%H:%M')}",
        })

    hr_span = (set_utc - rise_utc) / 12.0
    day_ruler = WEEKDAY_RULER[wd]
    r_idx = HORA_ORDER.index(day_ruler)
    horas: List[Dict[str, str]] = []
    for i in range(12):
        s = rise_utc + hr_span * i
        e = s + hr_span
        horas.append({
            "hora": i + 1,
            "ruler": HORA_ORDER[(r_idx + i) % 7],
            "window": f"{s.astimezone(tz).strftime('%H:%M')}–{e.astimezone(tz).strftime('%H:%M')}",
        })

    return {
        "date": local_date.isoformat(),
        "timezone": timezone,
        "vara": VARAS[wd],
        "choghadiyas": choghadiyas,
        "horas": horas,
        "disclaimer": DISCLAIMER,
    }
