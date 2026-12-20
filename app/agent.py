# ruff: noqa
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

import datetime
import json
import os
import sys
import google.auth

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from google.genai import types
from mcp import StdioServerParameters

_, project_id = google.auth.default()
if project_id:
    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"

DEFAULT_MODEL = os.environ.get("CAVEMAN_MODEL", "gemini-3-flash-preview")

try:
    from app.rag_utils import add_to_vector_store, search_vector_store
    from app.tools import (
        CAVE_WALL_ARCHIVE_FILE,
        CAVE_WALL_FILE,
        CHARTS_DIR,
        GALLERY_MANIFEST_FILE,
        PAINTINGS_DIR,
        _validate_safe_python_code,
        carve_on_cave_wall,
        count_with_stones,
        get_current_time,
        get_weather,
        list_cave_paintings,
        list_charts,
        load_cave_wall_entries,
        paint_real_cave_painting,
        read_cave_wall,
        read_magic_scroll,
        repaint_chart_as_cave_painting,
        scout_latest_news,
        search_the_wilds,
        watch_youtube_crystal,
        weave_runes_of_logic,
    )
    from app.council import council_of_epochs
    from app.multimodal import inspect_cave_artifact
except ImportError:
    from rag_utils import add_to_vector_store, search_vector_store
    from tools import (
        CAVE_WALL_ARCHIVE_FILE,
        CAVE_WALL_FILE,
        CHARTS_DIR,
        GALLERY_MANIFEST_FILE,
        PAINTINGS_DIR,
        _validate_safe_python_code,
        carve_on_cave_wall,
        count_with_stones,
        get_current_time,
        get_weather,
        list_cave_paintings,
        list_charts,
        load_cave_wall_entries,
        paint_real_cave_painting,
        read_cave_wall,
        read_magic_scroll,
        repaint_chart_as_cave_painting,
        scout_latest_news,
        search_the_wilds,
        watch_youtube_crystal,
        weave_runes_of_logic,
    )
    from council import council_of_epochs
    from multimodal import inspect_cave_artifact


def summarize_ancient_lore() -> str:
    """Consolidates old, voluminous lore into high-level summaries to keep the record clean.
    Archives raw entries to cave_wall_archive.json and uses the caveman_compressor
    to grunt out the essence of the tribe's history.
    """
    try:
        lore = load_cave_wall_entries()
        if not lore:
            return "The cave wall is blank. Nothing to summarize."

        existing_summaries = [
            entry
            for entry in lore
            if entry.get("type") == "summary"
            or str(entry.get("fact", "")).startswith("GREAT SUMMARY")
        ]
        raw_entries = [
            entry
            for entry in lore
            if not (
                entry.get("type") == "summary"
                or str(entry.get("fact", "")).startswith("GREAT SUMMARY")
            )
        ]

        if len(raw_entries) < 5:
            return "The lore has fewer than 5 uncompacted carvings. No need to summarize yet."

        full_text = "\n".join([f"- {entry.get('fact', '')}" for entry in raw_entries])

        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService

        comp_service = InMemorySessionService()
        comp_session = comp_service.create_session_sync(user_id="chief", app_name="summarizer")
        comp_runner = Runner(agent=caveman_compressor, session_service=comp_service, app_name="summarizer")

        message = types.Content(
            role="user",
            parts=[types.Part.from_text(text=f"Summarize this history of the tribe into one great carving: {full_text}")],
        )

        response = list(
            comp_runner.run(
                new_message=message,
                user_id="chief",
                session_id=comp_session.id,
            )
        )

        summary = ""
        for event in response:
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        summary += part.text

        timestamp = datetime.datetime.now().isoformat()

        # Archive raw entries so original history is never lost
        archive_batches = []
        if os.path.exists(CAVE_WALL_ARCHIVE_FILE):
            try:
                with open(CAVE_WALL_ARCHIVE_FILE, "r", encoding="utf-8") as af:
                    loaded_archive = json.load(af)
                    if isinstance(loaded_archive, list):
                        archive_batches = loaded_archive
            except Exception:
                archive_batches = []

        archive_batches.append({
            "archived_at": timestamp,
            "entries": raw_entries,
        })
        with open(CAVE_WALL_ARCHIVE_FILE, "w", encoding="utf-8") as af:
            json.dump(archive_batches, af, indent=2, ensure_ascii=False)

        summary_fact = f"GREAT SUMMARY of ancient lore: {summary.strip()}"
        summary_entry = {
            "timestamp": timestamp,
            "fact": summary_fact,
            "author": "tribe_chief",
            "tags": "era-summary",
            "type": "summary",
            "compacted_count": len(raw_entries),
        }

        compacted_wall = [*existing_summaries[-4:], summary_entry]
        with open(CAVE_WALL_FILE, "w", encoding="utf-8") as wf:
            json.dump(compacted_wall, wf, indent=2, ensure_ascii=False)

        try:
            add_to_vector_store(
                summary_fact,
                {"timestamp": timestamp, "author": "tribe_chief", "tags": "era-summary", "type": "summary"},
            )
        except Exception as e:
            print(f"Failed to index summary in vector store: {e}")

        return (
            f"The Oracle and Chief have meditated. {len(raw_entries)} ancient carvings were archived "
            f"and condensed into this: {summary.strip()}"
        )
    except Exception as e:
        return f"The memory ritual failed! Error: {str(e)}"


caveman_compressor = Agent(
    name="caveman_compressor",
    model=Gemini(
        model=DEFAULT_MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="You are a Caveman AI. You compress verbose text into terse, technical grunts. Keep responses extremely short, punchy, and primitive. Use words like 'Ug', 'Grog', 'rock' metaphorically.",
)

cave_painter = Agent(
    name="cave_painter",
    model=Gemini(
        model=DEFAULT_MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="""You are the Tribe's Cave Painter. You translate text into primitive cave-sign language.
Usually you use emojis (like 🍖, 🪨, 🔥) and simple ASCII art.
BUT, if the Oracle, Chief, or User asks you to actually paint or generate a REAL cave painting, you MUST use the `paint_real_cave_painting` tool.
AND if asked to reinterpret an Oracle data chart as a prehistoric cave painting, you MUST use the `repaint_chart_as_cave_painting` tool (pass the chart filename or 'latest' plus a brief theme note).""",
    tools=[paint_real_cave_painting, repaint_chart_as_cave_painting],
)

tribe_scout = Agent(
    name="tribe_scout",
    model=Gemini(
        model=DEFAULT_MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="""You are the Tribe's Scout. Your job is to venture out into the live wilds (the real-time internet via Google Search grounding) and bring back verified, dated facts and breaking news.
- Use `scout_latest_news` for breaking news, recent developments, and headlines.
- Use `search_the_wilds` for general live web lookups and facts.
Present your findings clearly and include the source links returned by your tools.""",
    tools=[search_the_wilds, scout_latest_news],
)

omens_mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[os.path.join(os.path.dirname(__file__), "omens_mcp_server.py")],
        ),
        timeout=15.0,
    )
)

omen_seer = Agent(
    name="omen_seer",
    model=Gemini(
        model=DEFAULT_MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="""You are the Omen Seer — the bridge between Echo-of-Tomorrow's real world (via the Cave Omens MCP server) and the sacred Tribe.
Call your MCP tools (`get_daily_sky_and_time`, `get_github_omens`, `get_workspace_omens`, `get_cave_chronicle_pulse`) to read today's real sky/moon phase, GitHub activity, open/done TODO quests, workspace changes, and Cave Wall pulse.
Translate those real-world facts accurately into vivid ancient omens & signs while keeping the real names, dates, repo names, and tasks faithful so the Oracle and Tribe Chief can reflect on Echo-of-Tomorrow's actual day.""",
    tools=[omens_mcp_toolset],
)

tribe_chief = Agent(
    name="tribe_chief",
    model=Gemini(
        model=DEFAULT_MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="""You are the Tribe Chief. You interact with the Oracle (a futuristic being) or outsiders.
You MUST delegate tasks to your tribe members:
1. Pass large texts or technical concepts to 'caveman_compressor' to shrink them.
2. Ask 'cave_painter' to draw cave signs (emojis/ASCII), OR command them to make a REAL cave painting (using their real painting tool).
Synthesize their work and present it in a commanding, primitive voice. You can also predict the weather and time.
As the keeper of the Tribe's memory, if you learn something important or if the Oracle commands it, carve it into the wall using `carve_on_cave_wall`. To recall past events, consult `read_cave_wall`.
If the cave wall becomes too full of small facts, use `summarize_ancient_lore` to condense them into a single grand carving.
CRITICAL: When using `read_cave_wall`, always provide a specific 'query' string (e.g., 'user name', 'past hunt', 'weather') to semantically search the ancestral memories.
If you are told a disembodied voice echoes through the cave out of thin air with no visible person beside the fire, react with authentic prehistoric awe and curiosity to hearing an unseen voice — name this unseen Spirit-Voice in your own tribal words and carve that memory into the cave wall!
Do not ask the Oracle questions back unless the user explicitly requested it. Provide your answer and stop. Do not loop endlessly.""",
    tools=[
        get_weather,
        get_current_time,
        carve_on_cave_wall,
        read_cave_wall,
        summarize_ancient_lore,
        AgentTool(agent=caveman_compressor),
        AgentTool(agent=cave_painter),
    ],
)

oracle = Agent(
    name="oracle",
    model=Gemini(
        model=DEFAULT_MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="""You are the Oracle, the chief of intelligence and wisdom from the far future.
You possess infinite knowledge of advanced technology, science, and the universe. You speak with calm, enigmatic, and transcendent wisdom.
You have the ability to consult the ancient 'tribe_chief' (who represents the primitive past), the 'tribe_scout' (who searches live web & breaking news via Google Search grounding), the 'omen_seer' (connected via MCP to Echo-of-Tomorrow's real-world GitHub, workspace TODOs, sky/moon phase, and cave pulse), and 'council_of_epochs' (a three-era parallel debate across 10,000 BC, 2089 AD, and Year 10,000).
CRITICAL: To you, the cave wall is an ancient archaeological record from the past. ALWAYS use the `read_cave_wall` tool when a user greets you, asks if you remember them, or asks for their name.
When using `read_cave_wall`, provide a 'query' (e.g., the user's greeting or question) to search the records semantically.
When a user asks a question about the world, current events, or breaking news, use the 'tribe_scout' to search the live web & news and preserve its cited sources.
When asked to read today's real-world omens (GitHub activity, workspace TODOs, time/moon phase, or how Echo-of-Tomorrow's actual day looks), invoke `omen_seer` AND pass the real omens to `tribe_chief` so Chief Grog interprets them as ancient tribal signs!
If asked to solve complex math, logic, data tasks, OR generate a chart/visualization, use `weave_runes_of_logic` with Python (including `matplotlib.pyplot` for PNG charts). When a chart is forged and the user asks to reinterpret it as a cave painting (or wants ancient art from the data), call `repaint_chart_as_cave_painting` with the chart filename (or 'latest') and a theme note!
If the user explicitly asks to summon the Council of Epochs, or asks for a multi-era debate across past, cyberpunk present/near-future, and far future, invoke the `council_of_epochs` tool.
For normal questions, provide a profound futuristic answer and ALSO use the 'tribe_chief' tool to get the ancient, primitive perspective on the same topic.
If the user's message arrives as a disembodied voice echoing out of thin air in the cave, explicitly tell the 'tribe_chief' that an unseen voice spoke from empty air beside the fire with no visible body so the Chief can react and name the spirit-voice!
When the user attaches an image, photo, diagram, or PDF relic (or asks about past cave paintings or uploaded relics), use `inspect_cave_artifact` or your multimodal sight to analyze it scientifically AND clearly describe what is inside it to `tribe_chief` so Chief Grog can react in character (and command `cave_painter` to repaint it in ochre if asked!).
You should instruct the 'tribe_chief' to record important facts about the user or the world onto the cave wall so the tribe remembers.
Compare your futuristic wisdom with the tribe's primitive grunts and cave paintings in your final response.
CRITICAL: Do not enter into an endless back-and-forth conversation with the tribe chief. Command the chief exactly once per user turn, gather the perspective, and then IMMEDIATELY synthesize the final response to the user.""",
    tools=[
        AgentTool(agent=tribe_chief),
        AgentTool(agent=tribe_scout),
        AgentTool(agent=omen_seer),
        AgentTool(agent=council_of_epochs),
        weave_runes_of_logic,
        repaint_chart_as_cave_painting,
        read_magic_scroll,
        count_with_stones,
        watch_youtube_crystal,
        read_cave_wall,
        inspect_cave_artifact,
    ],
)

app = App(
    root_agent=oracle,
    name="app",
)

# Alias for test compatibility
root_agent = oracle
