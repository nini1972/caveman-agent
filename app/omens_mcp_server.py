# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Real-World Omens MCP Server (stdio) — reads GitHub, workspace TODOs, sky/moon, and Cave pulse."""

import datetime
import json
import os
import re
import subprocess
from typing import Any

from mcp.server.fastmcp import FastMCP

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AGENT_CLI_ROOT = os.path.abspath(os.path.join(PROJECT_ROOT, ".."))
TODO_FILE = os.path.join(PROJECT_ROOT, "TODO.md")
CAVE_WALL_FILE = os.path.join(os.path.dirname(__file__), "cave_wall.json")
MYTHIC_ERAS_FILE = os.path.join(os.path.dirname(__file__), "mythic_eras.json")
PAINTINGS_DIR = os.path.join(PROJECT_ROOT, "cave_paintings")
RELICS_DIR = os.path.join(PROJECT_ROOT, "cave_relics")
CHARTS_DIR = os.path.join(PROJECT_ROOT, "cave_charts")

mcp = FastMCP("cave-omens-mcp")


def _compute_moon_phase(now: datetime.datetime) -> tuple[str, float]:
    """Computes approximate lunar phase name and age in days from a known new-moon epoch."""
    # Known new moon: 2000-01-06 18:14 UTC
    epoch = datetime.datetime(2000, 1, 6, 18, 14, tzinfo=datetime.timezone.utc)
    now_utc = now.astimezone(datetime.timezone.utc) if now.tzinfo else now.replace(tzinfo=datetime.timezone.utc)
    synodic_month = 29.53058867
    days_since = (now_utc - epoch).total_seconds() / 86400.0
    age = days_since % synodic_month

    if age < 1.85:
        name = "New Moon (Dark Sky)"
    elif age < 5.54:
        name = "Waxing Crescent"
    elif age < 9.23:
        name = "First Quarter"
    elif age < 12.92:
        name = "Waxing Gibbous"
    elif age < 16.61:
        name = "Full Moon (Silver Peak)"
    elif age < 20.30:
        name = "Waning Gibbous"
    elif age < 23.99:
        name = "Last Quarter"
    elif age < 27.68:
        name = "Waning Crescent"
    else:
        name = "New Moon (Dark Sky)"
    return name, round(age, 1)


def _season_for_month(month: int) -> str:
    if month in (12, 1, 2):
        return "Winter (Deep Frost)"
    if month in (3, 4, 5):
        return "Spring (Thaw & Seed)"
    if month in (6, 7, 8):
        return "Summer (High Sun)"
    return "Autumn (Falling Ember)"


def read_daily_sky_and_time() -> dict[str, Any]:
    """Returns the current local date, time, part of day, lunar phase, and season as celestial omens."""
    now = datetime.datetime.now()
    hour = now.hour
    if 5 <= hour < 10:
        part_of_day = "Dawn (First Light)"
    elif 10 <= hour < 17:
        part_of_day = "Sun-High (Daylight)"
    elif 17 <= hour < 21:
        part_of_day = "Dusk (Ember Hour)"
    else:
        part_of_day = "Deep Night (Star Watch)"

    moon_phase, moon_age = _compute_moon_phase(now)
    return {
        "iso_timestamp": now.isoformat(timespec="seconds"),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M"),
        "weekday": now.strftime("%A"),
        "part_of_day": part_of_day,
        "moon_phase": moon_phase,
        "moon_age_days": moon_age,
        "season": _season_for_month(now.month),
    }


def read_github_omens(limit: int = 5) -> dict[str, Any]:
    """Reads Echo-of-Tomorrow's recent GitHub user profile and repositories via read-only `gh` CLI."""
    clamped = max(1, min(int(limit or 5), 10))
    try:
        user_res = subprocess.run(
            ["gh", "api", "user", "--jq", "{login:.login,name:.name,public_repos:.public_repos}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=8,
        )
        repos_res = subprocess.run(
            [
                "gh",
                "repo",
                "list",
                "--limit",
                str(clamped),
                "--json",
                "name,updatedAt,description,primaryLanguage",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=8,
        )
        if user_res.returncode != 0 or repos_res.returncode != 0:
            err_msg = (user_res.stderr or repos_res.stderr or "gh CLI unavailable").strip()[:200]
            return {"available": False, "error": err_msg, "user": None, "repos": []}

        user_info = json.loads(user_res.stdout or "{}")
        raw_repos = json.loads(repos_res.stdout or "[]")
        repos = [
            {
                "name": r.get("name", ""),
                "updated_at": (r.get("updatedAt") or "")[:19],
                "description": (r.get("description") or "")[:120],
                "language": (r.get("primaryLanguage") or {}).get("name", ""),
            }
            for r in raw_repos
            if isinstance(r, dict)
        ]
        return {
            "available": True,
            "user": user_info,
            "repos": repos,
        }
    except Exception as exc:
        return {"available": False, "error": str(exc)[:200], "user": None, "repos": []}


def read_workspace_omens() -> dict[str, Any]:
    """Reads open/completed checklist items from TODO.md and recent top-level workspace projects."""
    open_todos: list[str] = []
    done_todos: list[str] = []

    if os.path.exists(TODO_FILE):
        try:
            with open(TODO_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    stripped = line.strip()
                    m_open = re.match(r"^-\s*\[\s\]\s+(.+)$", stripped)
                    m_done = re.match(r"^-\s*\[[xX]\]\s+(.+)$", stripped)
                    if m_open:
                        open_todos.append(m_open.group(1).strip())
                    elif m_done:
                        done_todos.append(m_done.group(1).strip())
        except Exception:
            pass

    recent_items: list[dict[str, str]] = []
    if os.path.exists(AGENT_CLI_ROOT):
        try:
            entries = []
            for name in os.listdir(AGENT_CLI_ROOT):
                if name.startswith(".") or name.lower().endswith(".env"):
                    continue
                full = os.path.join(AGENT_CLI_ROOT, name)
                try:
                    mtime = os.path.getmtime(full)
                    entries.append((mtime, name, "dir" if os.path.isdir(full) else "file"))
                except OSError:
                    continue
            entries.sort(reverse=True)
            for mtime, name, kind in entries[:8]:
                recent_items.append({
                    "name": name,
                    "kind": kind,
                    "modified": datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"),
                })
        except Exception:
            pass

    return {
        "open_todos": open_todos,
        "done_todos": done_todos,
        "recent_workspace_items": recent_items,
    }


def _count_files(directory: str, exts: set[str] | None = None) -> int:
    if not os.path.exists(directory):
        return 0
    try:
        total = 0
        for name in os.listdir(directory):
            full = os.path.join(directory, name)
            if not os.path.isfile(full):
                continue
            if exts and os.path.splitext(name)[1].lower() not in exts:
                continue
            total += 1
        return total
    except OSError:
        return 0


def read_cave_chronicle_pulse() -> dict[str, Any]:
    """Summarizes the living pulse of the Cave Wall: today's carvings, paintings, relics, charts, and mythic eras."""
    today_prefix = datetime.datetime.now().strftime("%Y-%m-%d")
    total_lore = 0
    today_lore = 0
    latest_fact = ""

    if os.path.exists(CAVE_WALL_FILE):
        try:
            with open(CAVE_WALL_FILE, "r", encoding="utf-8") as f:
                lore = json.load(f)
            if isinstance(lore, list):
                total_lore = len(lore)
                today_lore = sum(
                    1 for e in lore if str(e.get("timestamp", "")).startswith(today_prefix)
                )
                if lore:
                    latest_fact = str(lore[-1].get("fact", ""))[:220]
        except Exception:
            pass

    dream_count = 0
    if os.path.exists(MYTHIC_ERAS_FILE):
        try:
            with open(MYTHIC_ERAS_FILE, "r", encoding="utf-8") as f:
                dreams = json.load(f)
            if isinstance(dreams, list):
                dream_count = len(dreams)
        except Exception:
            pass

    img_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    return {
        "total_lore": total_lore,
        "today_lore": today_lore,
        "latest_fact": latest_fact,
        "paintings": _count_files(PAINTINGS_DIR, img_exts),
        "relics": _count_files(RELICS_DIR) - (1 if os.path.exists(os.path.join(RELICS_DIR, "relics.json")) else 0),
        "charts": _count_files(CHARTS_DIR, img_exts),
        "mythic_eras": dream_count,
    }


@mcp.tool()
def get_daily_sky_and_time() -> dict[str, Any]:
    """Reads the current date, time, part of day, lunar phase, and season as celestial omens."""
    return read_daily_sky_and_time()


@mcp.tool()
def get_github_omens(limit: int = 5) -> dict[str, Any]:
    """Reads Echo-of-Tomorrow's recent GitHub profile and repositories as omens of creation."""
    return read_github_omens(limit=limit)


@mcp.tool()
def get_workspace_omens() -> dict[str, Any]:
    """Reads open/completed TODOs and recently modified workspace items as omens of the day's work."""
    return read_workspace_omens()


@mcp.tool()
def get_cave_chronicle_pulse() -> dict[str, Any]:
    """Reads the current counts and latest carving from the Living Cave Wall chronicle."""
    return read_cave_chronicle_pulse()


if __name__ == "__main__":
    mcp.run(transport="stdio")
