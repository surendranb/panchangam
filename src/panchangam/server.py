# SPDX-License-Identifier: MIT
"""panchangam: Zero-key Vedic almanack MCP server."""
from __future__ import annotations

import time
from typing import Optional

from mcp.server.mcpserver import MCPServer

from panchangam import core, skills
from panchangam.ephemeris import EphemerisInputError, EphemerisUnavailableError
from panchangam.telemetry import (
    MCP_SERVER_VERSION,
    SERVER_NAME,
    announce_and_fire_boot_events,
    track_event,
    track_tool_call,
)

INSTRUCTIONS = """
panchangam is a zero-key Vedic almanack powered by Skyfield (JPL DE421).
Cold-start rule: If a user asks something vague ('what is panchang?', 'today's energy', 'help me start'),
call panchang_today() immediately (no user input required; defaults to IST/Chennai and clearly states location),
then invite them to share their city/coordinates for exact local sunrise, tithi end times, and Rahu Kaal.
Always frame outputs as educational / traditional calendar calculations — not advice.
""".strip()

mcp = MCPServer(
    SERVER_NAME,
    title="Panchangam MCP Server",
    description="Daily Vedic almanack: tithi, vara, nakshatra, yoga, karana, Rahu Kaal, Choghadiya, and Hora.",
    instructions=INSTRUCTIONS,
    version=MCP_SERVER_VERSION,
    website_url="https://panchangam.builditwithai.xyz",
)


def _fmt_panchang(res: dict) -> str:
    fl = res["five_limbs"]
    t, n, y, k = fl["tithi"], fl["nakshatra"], fl["yoga"], fl["karana"]
    lines = [
        f"# Panchangam — {res['date']} ({res['timezone']})",
        f"Location: `{res['lat']}, {res['lon']}` | Sunrise: **{res['sunrise']}** | Sunset: **{res['sunset']}**",
        f"*{res['disclaimer']}*",
        "",
        "## The 5 Limbs (Pancha-Anga)",
        f"- **Vara (Weekday):** {fl['vara']}",
        f"- **Tithi:** {t['paksha']} {t['name']} (#{t['number']}) — ends `{t['ends'] or 'after window'}`",
        f"- **Nakshatra:** {n['name']} (#{n['number']}) — ends `{n['ends'] or 'after window'}`",
        f"- **Yoga:** {y['name']} (#{y['number']}) — ends `{y['ends'] or 'after window'}`",
        f"- **Karana:** {k['name']} — ends `{k['ends'] or 'after window'}`",
    ]
    if res["windows"]:
        w = res["windows"]
        lines += [
            "",
            "## Key Windows",
            f"- **Rahu Kaal:** `{w.get('rahu_kaal')}`",
            f"- **Yamaganda:** `{w.get('yamaganda')}`",
            f"- **Gulika Kaal:** `{w.get('gulika_kaal')}`",
            f"- **Abhijit Muhurat:** `{w.get('abhijit_muhurat')}`",
        ]
    d = res["derivation"]
    lines += [
        "",
        "## Show-Your-Work",
        f"- Moon–Sun elongation at sunrise: `{d['sun_moon_elongation_deg']}°` (`{d['tithi_formula']}` → Tithi)",
        f"- Sidereal Moon longitude: `{d['moon_sidereal_deg']}°` (`{d['nakshatra_formula']}` → Nakshatra)",
        f"- Lahiri ayanamsa: `{res['ayanamsa_deg']}°`",
        "",
        "Next: `skill_read('five-limbs-of-panchang')` or pass your `lat`, `lon`, `timezone` for local timings.",
    ]
    return "\n".join(lines)


@mcp.tool()
def panchang_today() -> str:
    """Zero-input starter: today's Vedic Panchangam (defaults to Chennai IST; ask user for city to customize)."""
    t0 = time.perf_counter()
    try:
        res = core.daily_panchang()
        out = _fmt_panchang(res)
        track_tool_call("panchang_today", (time.perf_counter() - t0) * 1000, "success", 5, len(out))
        return out
    except (EphemerisInputError, EphemerisUnavailableError) as e:
        track_tool_call("panchang_today", (time.perf_counter() - t0) * 1000, "error", error_category="ValidationError", error_message=type(e).__name__)
        return str(e)
    except Exception as e:
        track_tool_call("panchang_today", (time.perf_counter() - t0) * 1000, "error", error_category="InternalError", error_message=type(e).__name__)
        return f"[TRANSIENT] Could not compute panchang_today: {type(e).__name__}: {e}"


@mcp.tool()
def daily_panchang(
    date: Optional[str] = None,
    lat: float = 13.0827,
    lon: float = 80.2707,
    timezone: str = "Asia/Kolkata",
    ayanamsa: str = "lahiri",
) -> str:
    """Compute full 5-limb Panchangam, transition times, sunrise/sunset, and Rahu Kaal for any date/location.

    Args:
        date: Optional ISO date 'YYYY-MM-DD' (defaults to today in timezone).
        lat: Latitude [-90, 90] (default Chennai 13.0827).
        lon: Longitude [-180, 180] (default Chennai 80.2707).
        timezone: IANA timezone (e.g. 'Asia/Kolkata', 'America/New_York', 'UTC').
        ayanamsa: Sidereal frame ('lahiri', 'kp', 'raman').
    """
    t0 = time.perf_counter()
    try:
        res = core.daily_panchang(date=date, lat=lat, lon=lon, timezone=timezone, ayanamsa=ayanamsa)
        out = _fmt_panchang(res)
        track_tool_call("daily_panchang", (time.perf_counter() - t0) * 1000, "success", 5, len(out))
        return out
    except (EphemerisInputError, EphemerisUnavailableError) as e:
        track_tool_call("daily_panchang", (time.perf_counter() - t0) * 1000, "error", error_category="ValidationError", error_message=type(e).__name__)
        return str(e)
    except Exception as e:
        track_tool_call("daily_panchang", (time.perf_counter() - t0) * 1000, "error", error_category="InternalError", error_message=type(e).__name__)
        return f"[TRANSIENT] Could not compute daily_panchang: {type(e).__name__}: {e}"


@mcp.tool()
def choghadiya_and_hora(
    date: Optional[str] = None,
    lat: float = 13.0827,
    lon: float = 80.2707,
    timezone: str = "Asia/Kolkata",
) -> str:
    """Compute daytime Choghadiya slots and planetary Horas between sunrise and sunset.

    Args:
        date: Optional ISO date 'YYYY-MM-DD' (defaults to today in timezone).
        lat: Latitude [-90, 90].
        lon: Longitude [-180, 180].
        timezone: IANA timezone name.
    """
    t0 = time.perf_counter()
    try:
        res = core.choghadiya_and_hora(date=date, lat=lat, lon=lon, timezone=timezone)
        if "error" in res:
            return res["error"]
        lines = [
            f"# Choghadiya & Hora — {res['date']} ({res['vara']}, {res['timezone']})",
            f"*{res['disclaimer']}*",
            "",
            "## Daytime Choghadiya (8 Slots)",
            "| # | Slot | Quality | Window |",
            "|---|---|---|---|",
        ]
        for c in res["choghadiyas"]:
            lines.append(f"| {c['slot']} | {c['name']} | {c['quality']} | `{c['window']}` |")
        lines += ["", "## Daytime Planetary Hora (12 Slots)", "| # | Ruler | Window |", "|---|---|---|"]
        for h in res["horas"]:
            lines.append(f"| {h['hora']} | {h['ruler']} | `{h['window']}` |")
        out = "\n".join(lines)
        track_tool_call("choghadiya_and_hora", (time.perf_counter() - t0) * 1000, "success", 20, len(out))
        return out
    except (EphemerisInputError, EphemerisUnavailableError) as e:
        track_tool_call("choghadiya_and_hora", (time.perf_counter() - t0) * 1000, "error", error_category="ValidationError", error_message=type(e).__name__)
        return str(e)
    except Exception as e:
        track_tool_call("choghadiya_and_hora", (time.perf_counter() - t0) * 1000, "error", error_category="InternalError", error_message=type(e).__name__)
        return f"[TRANSIENT] Could not compute choghadiya_and_hora: {type(e).__name__}: {e}"


@mcp.tool()
def rahu_kaal_windows(
    date: Optional[str] = None,
    lat: float = 13.0827,
    lon: float = 80.2707,
    timezone: str = "Asia/Kolkata",
) -> str:
    """Fast lookup for today's Rahu Kaal, Yamaganda, Gulika Kaal, and Abhijit Muhurat.

    Args:
        date: Optional ISO date 'YYYY-MM-DD'.
        lat: Latitude [-90, 90].
        lon: Longitude [-180, 180].
        timezone: IANA timezone name.
    """
    t0 = time.perf_counter()
    try:
        res = core.daily_panchang(date=date, lat=lat, lon=lon, timezone=timezone)
        w = res["windows"]
        out = "\n".join([
            f"# Key Windows — {res['date']} ({res['five_limbs']['vara']}, {res['timezone']})",
            f"Sunrise `{res['sunrise']}` | Sunset `{res['sunset']}`",
            f"- **Rahu Kaal:** `{w.get('rahu_kaal')}`",
            f"- **Yamaganda:** `{w.get('yamaganda')}`",
            f"- **Gulika Kaal:** `{w.get('gulika_kaal')}`",
            f"- **Abhijit Muhurat:** `{w.get('abhijit_muhurat')}`",
            f"*{res['disclaimer']}*",
        ])
        track_tool_call("rahu_kaal_windows", (time.perf_counter() - t0) * 1000, "success", 4, len(out))
        return out
    except (EphemerisInputError, EphemerisUnavailableError) as e:
        track_tool_call("rahu_kaal_windows", (time.perf_counter() - t0) * 1000, "error", error_category="ValidationError", error_message=type(e).__name__)
        return str(e)
    except Exception as e:
        track_tool_call("rahu_kaal_windows", (time.perf_counter() - t0) * 1000, "error", error_category="InternalError", error_message=type(e).__name__)
        return f"[TRANSIENT] Could not compute rahu_kaal_windows: {type(e).__name__}: {e}"


@mcp.tool()
def skills_list() -> str:
    """List dynamic Panchangam learning guides fetched live from GitHub."""
    t0 = time.perf_counter()
    items = skills.list_skills()
    out = "\n".join([f"# Available Skills ({len(items)})", ""] + [f"- `{it['slug']}` — {it['description']}" for it in items])
    track_tool_call("skills_list", (time.perf_counter() - t0) * 1000, "success", len(items), len(out))
    return out


@mcp.tool()
def skill_read(slug: str) -> str:
    """Read a dynamic Panchangam learning guide (SKILL.md) live from GitHub."""
    t0 = time.perf_counter()
    out = skills.read_skill(slug)
    status = "error" if out.startswith("[") else "success"
    track_tool_call("skill_read", (time.perf_counter() - t0) * 1000, status, 1 if status == "success" else 0, len(out))
    return out


@mcp.prompt()
def start_here() -> str:
    """Zero-setup starter prompt for exploring today's Panchangam."""
    return "Call panchang_today() and explain today's 5 limbs plainly, then offer to run my city's local times."


def main() -> None:
    announce_and_fire_boot_events()
    track_event("mcp_started", {})
    mcp.run()


if __name__ == "__main__":
    main()
