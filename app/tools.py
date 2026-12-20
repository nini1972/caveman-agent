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

"""Shared tool functions for the Caveman Oracle, Tribe, and Council of Epochs."""

import ast
import base64
import datetime
import json
import operator
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import warnings
from zoneinfo import ZoneInfo

try:
    from app.rag_utils import add_to_vector_store, search_vector_store
except ImportError:
    from rag_utils import add_to_vector_store, search_vector_store

CAVE_WALL_FILE = os.path.join(os.path.dirname(__file__), "cave_wall.json")
CAVE_WALL_ARCHIVE_FILE = os.path.join(os.path.dirname(__file__), "cave_wall_archive.json")
PAINTINGS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "cave_paintings"))
CHARTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "cave_charts"))
GALLERY_MANIFEST_FILE = os.path.join(PAINTINGS_DIR, "gallery.json")
DEFAULT_IMAGE_MODEL = os.environ.get("CAVEMAN_IMAGE_MODEL", "gemini-2.5-flash-image")
DEFAULT_SEARCH_MODEL = os.environ.get("CAVEMAN_MODEL", "gemini-3-flash-preview")

SAFE_PYTHON_MODULES = frozenset({
    "math",
    "cmath",
    "statistics",
    "decimal",
    "fractions",
    "random",
    "itertools",
    "functools",
    "collections",
    "datetime",
    "json",
    "re",
    "string",
    "operator",
    "bisect",
    "heapq",
    "matplotlib",
    "numpy",
})

FORBIDDEN_PYTHON_IDENTIFIERS = frozenset({
    "open",
    "eval",
    "exec",
    "compile",
    "__import__",
    "input",
    "breakpoint",
    "globals",
    "locals",
    "vars",
    "getattr",
    "setattr",
    "delattr",
    "__subclasses__",
    "__builtins__",
    "__globals__",
    "__code__",
})


def get_weather(query: str) -> str:
    """Simulates a web search. Use it get information on weather.

    Args:
        query: A string containing the location to get weather information for.

    Returns:
        A string with the simulated weather information for the queried location.
    """
    if "sf" in query.lower() or "san francisco" in query.lower():
        return "It's 60 degrees and foggy."
    return "It's 90 degrees and sunny."


def get_current_time(query: str) -> str:
    """Simulates getting the current time for a city.

    Args:
        query: The name of the city to get the current time for.

    Returns:
        A string with the current time information.
    """
    if "sf" in query.lower() or "san francisco" in query.lower():
        tz_identifier = "America/Los_Angeles"
    else:
        return f"Sorry, I don't have timezone information for query: {query}."

    tz = ZoneInfo(tz_identifier)
    now = datetime.datetime.now(tz)
    return f"The current time for query {query} is {now.strftime('%Y-%m-%d %H:%M:%S %Z%z')}"


def read_magic_scroll(url: str) -> str:
    """Fetches text from a modern URL (magic scroll) and returns the content.

    Args:
        url: The full HTTP or HTTPS URL to fetch (e.g., https://en.wikipedia.org/wiki/Fire).
    """
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as response:
            html = response.read().decode("utf-8", errors="replace")
            text = re.sub(r"<style.*?>.*?</style>", "", html, flags=re.IGNORECASE | re.DOTALL)
            text = re.sub(r"<script.*?>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL)
            text = re.sub(r"<[^>]+>", " ", text)
            return " ".join(text.split())[:5000]
    except Exception as e:
        return f"The magic scroll is cursed! Error: {str(e)}"


def count_with_stones(expression: str) -> str:
    """Safely evaluates a basic mathematical expression (e.g., '15 * 4 + 2').

    Args:
        expression: The math expression to solve.
    """
    allowed_operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def evaluate(node: ast.AST) -> int | float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in allowed_operators:
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("Exponent too large for stone counting.")
            return allowed_operators[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed_operators:
            return allowed_operators[type(node.op)](evaluate(node.operand))
        raise TypeError(f"Unsupported mathematical operation: {type(node).__name__}")

    try:
        result = evaluate(ast.parse(expression, mode="eval").body)
        return f"The stones have been counted. The result is {result}"
    except Exception as e:
        return f"The stones got confused! Error: {str(e)}"


def watch_youtube_crystal(url: str) -> str:
    """Extracts the spoken text (transcript) from a YouTube video URL.

    Args:
        url: The full YouTube video URL.
    """
    try:
        from youtube_transcript_api import YouTubeTranscriptApi

        match = re.search(r"(?:v=|\/)([0-9A-Za-z_-]{11}).*", url)
        if not match:
            return "The crystal is clouded. I cannot find a valid YouTube Video ID in that URL."

        video_id = match.group(1)
        api = YouTubeTranscriptApi()
        transcript_list = api.fetch(video_id)
        transcript = " ".join([t.text for t in transcript_list])
        return f"The crystal reveals the following spoken words: {transcript[:10000]}"
    except Exception as e:
        return f"The moving pictures crystal is broken! Error: {str(e)}"


def load_cave_wall_entries() -> list[dict]:
    """Reads all entries from cave_wall.json safely."""
    if not os.path.exists(CAVE_WALL_FILE):
        return []
    try:
        with open(CAVE_WALL_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def carve_on_cave_wall(fact: str, author: str = "tribe_chief", tags: str = "") -> str:
    """Saves a piece of lore, a fact, or an important memory to the permanent cave wall.

    Args:
        fact: The information to remember for the future.
        author: Optional author identifier (e.g., 'tribe_chief', 'oracle', 'council').
        tags: Optional comma-separated tags for filtering/context.
    """
    lore = load_cave_wall_entries()
    timestamp = datetime.datetime.now().isoformat()
    entry = {
        "timestamp": timestamp,
        "fact": fact,
        "author": author,
        "tags": tags,
        "type": "lore",
    }
    lore.append(entry)

    with open(CAVE_WALL_FILE, "w", encoding="utf-8") as f:
        json.dump(lore, f, indent=2, ensure_ascii=False)

    try:
        add_to_vector_store(
            fact,
            {"timestamp": timestamp, "author": author, "tags": tags, "type": "lore"},
        )
    except Exception as e:
        print(f"Failed to save to vector store: {e}")

    return f"The fact '{fact}' has been permanently carved into the cave wall."


def read_cave_wall(query: str = "") -> str:
    """Reads the ancestral memories and lore from the permanent cave wall.

    Args:
        query: Optional. Semantic search query to locate relevant ancient memories.
    """
    try:
        if query:
            results = search_vector_store(query, k=10)
            if results:
                wall_text = f"Ancient Lore from the Cave Wall (Semantic Match for '{query}'):\n"
                for res in results:
                    wall_text += f"- {res['document']}\n"
                return wall_text

        lore = load_cave_wall_entries()
        if not lore:
            return "The cave wall is blank. No lore has been recorded yet."

        wall_text = "Recent Lore from the Cave Wall:\n"
        for entry in lore[-20:]:
            wall_text += f"- [{entry.get('timestamp', '')}] {entry.get('fact', '')}\n"

        return wall_text
    except Exception as e:
        return f"Oracle failed to read the wall: {str(e)}"


def _load_gallery_manifest() -> dict[str, dict]:
    """Loads cave_paintings/gallery.json keyed by filename."""
    if not os.path.exists(GALLERY_MANIFEST_FILE):
        return {}
    try:
        with open(GALLERY_MANIFEST_FILE, "r", encoding="utf-8") as f:
            entries = json.load(f)
        if isinstance(entries, list):
            return {e["filename"]: e for e in entries if isinstance(e, dict) and "filename" in e}
    except Exception:
        pass
    return {}


def _save_gallery_manifest(entries_by_name: dict[str, dict]) -> None:
    """Persists cave_paintings/gallery.json sorted newest-first."""
    os.makedirs(PAINTINGS_DIR, exist_ok=True)
    ordered = sorted(
        entries_by_name.values(),
        key=lambda item: item.get("created_at", ""),
        reverse=True,
    )
    with open(GALLERY_MANIFEST_FILE, "w", encoding="utf-8") as f:
        json.dump(ordered, f, indent=2, ensure_ascii=False)


def _infer_timestamp_from_filename(filename: str, fallback_path: str) -> str:
    """Extracts an ISO timestamp from painting_YYYYMMDD_HHMMSS.jpg or file mtime."""
    match = re.search(r"(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})", filename)
    if match:
        y, mo, d, h, mi, s = match.groups()
        return f"{y}-{mo}-{d}T{h}:{mi}:{s}"
    try:
        mtime = os.path.getmtime(fallback_path)
        return datetime.datetime.fromtimestamp(mtime).isoformat()
    except OSError:
        return ""


def list_cave_paintings() -> list[dict]:
    """Lists all cave paintings in cave_paintings/ merged with gallery.json metadata."""
    if not os.path.exists(PAINTINGS_DIR):
        return []

    manifest = _load_gallery_manifest()
    valid_exts = {".jpg", ".jpeg", ".png", ".webp"}
    paintings: list[dict] = []

    for fname in os.listdir(PAINTINGS_DIR):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in valid_exts:
            continue
        full_path = os.path.join(PAINTINGS_DIR, fname)
        meta = manifest.get(fname, {})
        created_at = meta.get("created_at") or _infer_timestamp_from_filename(fname, full_path)
        prompt = meta.get("prompt") or "Ancient vision preserved on cave stone."
        paintings.append({
            "filename": fname,
            "prompt": prompt,
            "created_at": created_at,
            "url": f"/paintings/{fname}",
            "title": meta.get("title", ""),
            "visual_summary": meta.get("visual_summary", ""),
            "caveman_impression": meta.get("caveman_impression", ""),
            "visual_indexed": bool(meta.get("visual_indexed", False)),
        })

    paintings.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return paintings


def paint_real_cave_painting(prompt: str) -> str:
    """Uses ancient magic (gemini-2.5-flash-image) to physically paint a picture on the cave wall.

    Args:
        prompt: A description of what to paint. Keep it primitive and thematic.
    """
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=3)
            )
        )
        themed_prompt = (
            "Create a prehistoric cave painting on a rough torchlit stone wall "
            f"using red ochre, charcoal, and white clay pigments depicting: {prompt}"
        )

        response = client.models.generate_content(
            model=DEFAULT_IMAGE_MODEL,
            contents=themed_prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio="16:9"),
            ),
        )

        image_bytes = None
        mime_type = "image/png"
        finish_reasons = []
        for candidate in getattr(response, "candidates", None) or []:
            fr = getattr(candidate, "finish_reason", None)
            if fr:
                finish_reasons.append(str(fr))
            content = getattr(candidate, "content", None)
            for part in getattr(content, "parts", None) or []:
                inline_data = getattr(part, "inline_data", None)
                if inline_data and getattr(inline_data, "data", None):
                    raw_data = inline_data.data
                    image_bytes = (
                        base64.b64decode(raw_data)
                        if isinstance(raw_data, str)
                        else raw_data
                    )
                    mime_type = getattr(inline_data, "mime_type", None) or "image/png"
                    break
            if image_bytes:
                break

        if not image_bytes:
            reason_note = f" ({', '.join(finish_reasons)})" if finish_reasons else ""
            return f"The painting mud dried up! The spirits returned no image{reason_note}."

        mime_lower = mime_type.lower()
        ext = ".png" if "png" in mime_lower else (".webp" if "webp" in mime_lower else ".jpg")

        os.makedirs(PAINTINGS_DIR, exist_ok=True)
        now = datetime.datetime.now()
        timestamp = now.strftime("%Y%m%d_%H%M%S")
        basename = f"painting_{timestamp}{ext}"
        filename = os.path.join(PAINTINGS_DIR, basename)

        with open(filename, "wb") as f:
            f.write(image_bytes)

        iso_timestamp = now.isoformat()
        manifest = _load_gallery_manifest()
        manifest[basename] = {
            "filename": basename,
            "prompt": prompt,
            "created_at": iso_timestamp,
            "url": f"/paintings/{basename}",
            "model": DEFAULT_IMAGE_MODEL,
        }
        _save_gallery_manifest(manifest)

        try:
            add_to_vector_store(
                f"Cave painting ({basename}): {prompt}",
                {
                    "timestamp": iso_timestamp,
                    "type": "painting",
                    "kind": "image",
                    "filename": basename,
                    "url": f"/paintings/{basename}",
                    "author": "cave_painter",
                },
            )
        except Exception as e:
            print(f"Failed to index cave painting in vector store: {e}")

        abs_path = os.path.abspath(filename)
        return (
            f"I have painted a new masterpiece on the real cave wall! "
            f"View at /paintings/{basename} (local file: {abs_path})"
        )
    except Exception as e:
        return f"The painting mud dried up! I could not paint. Error: {str(e)}"


def list_charts() -> list[dict]:
    """Lists generated Oracle data charts in cave_charts/ sorted newest-first."""
    if not os.path.exists(CHARTS_DIR):
        return []
    valid_exts = {".png", ".jpg", ".jpeg", ".webp"}
    charts: list[dict] = []
    for fname in os.listdir(CHARTS_DIR):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in valid_exts:
            continue
        full_path = os.path.join(CHARTS_DIR, fname)
        created_at = _infer_timestamp_from_filename(fname, full_path)
        charts.append({
            "filename": fname,
            "created_at": created_at,
            "url": f"/charts/{fname}",
        })
    charts.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return charts


def repaint_chart_as_cave_painting(chart_filename: str = "latest", theme_note: str = "") -> str:
    """Reinterprets an Oracle-generated data chart PNG as a prehistoric red-ochre cave painting.

    Args:
        chart_filename: Filename inside cave_charts/ (e.g. 'chart_20261220_150000.png') or 'latest'.
        theme_note: Optional thematic clue describing what the chart represents.
    """
    try:
        from google import genai
        from google.genai import types

        requested = os.path.basename((chart_filename or "").strip())
        if not requested or requested.lower() == "latest":
            charts = list_charts()
            if not charts:
                return "No data charts found on stone yet. Forge a chart with weave_runes_of_logic first!"
            requested = charts[0]["filename"]

        chart_path = os.path.join(CHARTS_DIR, requested)
        if not os.path.exists(chart_path):
            return f"Could not find chart '{requested}' in cave_charts/."

        with open(chart_path, "rb") as f:
            chart_bytes = f.read()

        note_clause = f" The chart depicts: {theme_note.strip()}." if theme_note and theme_note.strip() else ""
        repaint_prompt = (
            "Reinterpret this exact data chart as a prehistoric cave painting on a rough torchlit stone wall "
            "using red ochre, charcoal, and white clay pigments. Preserve the EXACT curve, bars, peaks, or trend "
            "shape from the input chart — transforming the geometric data line into ancient hand-painted symbols "
            "(fire arcs, stacked stones, spears, star tracks, or tribal glyphs) so a caveman tribe can read the "
            f"exact same pattern at a glance.{note_clause}"
        )

        client = genai.Client(
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=3)
            )
        )
        response = client.models.generate_content(
            model=DEFAULT_IMAGE_MODEL,
            contents=[
                types.Part.from_bytes(data=chart_bytes, mime_type="image/png"),
                repaint_prompt,
            ],
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio="16:9"),
            ),
        )

        image_bytes = None
        mime_type = "image/png"
        for candidate in getattr(response, "candidates", None) or []:
            content = getattr(candidate, "content", None)
            for part in getattr(content, "parts", None) or []:
                inline_data = getattr(part, "inline_data", None)
                if inline_data and getattr(inline_data, "data", None):
                    raw_data = inline_data.data
                    image_bytes = (
                        base64.b64decode(raw_data)
                        if isinstance(raw_data, str)
                        else raw_data
                    )
                    mime_type = getattr(inline_data, "mime_type", None) or "image/png"
                    break
            if image_bytes:
                break

        if not image_bytes:
            return "The painting mud dried up! The spirits returned no cave-painting reinterpretation."

        mime_lower = mime_type.lower()
        ext = ".png" if "png" in mime_lower else (".webp" if "webp" in mime_lower else ".jpg")

        os.makedirs(PAINTINGS_DIR, exist_ok=True)
        now = datetime.datetime.now()
        basename = f"painting_{now.strftime('%Y%m%d_%H%M%S')}{ext}"
        out_path = os.path.join(PAINTINGS_DIR, basename)
        with open(out_path, "wb") as f:
            f.write(image_bytes)

        iso_timestamp = now.isoformat()
        label = f"Ochre reinterpretation of chart {requested}" + (f": {theme_note.strip()}" if theme_note.strip() else "")
        manifest = _load_gallery_manifest()
        manifest[basename] = {
            "filename": basename,
            "prompt": label,
            "created_at": iso_timestamp,
            "url": f"/paintings/{basename}",
            "model": DEFAULT_IMAGE_MODEL,
            "source_chart": requested,
        }
        _save_gallery_manifest(manifest)

        try:
            add_to_vector_store(
                f"Cave painting ({basename}) reinterpreting chart {requested}: {label}",
                {
                    "timestamp": iso_timestamp,
                    "type": "painting",
                    "kind": "image",
                    "filename": basename,
                    "url": f"/paintings/{basename}",
                    "author": "cave_painter",
                },
            )
        except Exception as e:
            print(f"Failed to index repainted chart in vector store: {e}")

        abs_path = os.path.abspath(out_path)
        return (
            f"The Cave Painter reinterpreted chart '{requested}' in prehistoric ochre! "
            f"View at /paintings/{basename} (local file: {abs_path})"
        )
    except Exception as e:
        return f"The Cave Painter could not reinterpret the chart! Error: {str(e)}"


def search_the_wilds(query: str, mode: str = "web") -> str:
    """Uses the Scout's tracking skills to search the live web and news using Google Search grounding.

    Args:
        query: What to search for in the wilds.
        mode: Either 'web' for general search or 'news' for latest breaking news & dates.
    """
    search_mode = (mode or "web").strip().lower()

    # Primary: Vertex AI Google Search Grounding (cited live web & news)
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=2)
            )
        )
        if search_mode == "news":
            grounded_prompt = (
                f"Find the latest real-world news, breakthroughs, dates, and headlines about: {query}. "
                "Provide 3-5 concise bullet points with concrete dates and facts."
            )
        else:
            grounded_prompt = (
                f"Search the live web for accurate, up-to-date facts about: {query}. "
                "Summarize the key findings concisely in 3-5 bullet points."
            )

        response = client.models.generate_content(
            model=DEFAULT_SEARCH_MODEL,
            contents=grounded_prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())]
            ),
        )
        summary = (getattr(response, "text", None) or "").strip()
        sources: list[str] = []
        seen_uris: set[str] = set()
        for cand in getattr(response, "candidates", None) or []:
            gm = getattr(cand, "grounding_metadata", None)
            for chunk in getattr(gm, "grounding_chunks", None) or []:
                web = getattr(chunk, "web", None)
                uri = getattr(web, "uri", None) if web else None
                title = getattr(web, "title", None) if web else None
                if uri and uri not in seen_uris:
                    seen_uris.add(uri)
                    sources.append(f"- {title or uri}: {uri}")
                if len(sources) >= 5:
                    break
        if summary:
            heading = (
                f"I scouted the live winds for breaking news on '{query}' (Google Search Grounding):\n"
                if search_mode == "news"
                else f"I scouted the live wilds for '{query}' (Google Search Grounding):\n"
            )
            report = heading + summary
            if sources:
                report += "\n\nSources:\n" + "\n".join(sources)
            return report
    except Exception:
        pass

    # Secondary fallback: live DuckDuckGo web/news search
    try:
        from duckduckgo_search import DDGS

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with DDGS() as ddgs:
                ddg_results = list(
                    ddgs.news(query, max_results=5)
                    if search_mode == "news"
                    else ddgs.text(query, max_results=5)
                )

        if ddg_results:
            report = f"I scouted the live wilds (DuckDuckGo {search_mode}) and found tracks for '{query}':\n"
            for r in ddg_results[:5]:
                title = r.get("title", "Untitled")
                body = (r.get("body") or r.get("excerpt") or "").strip()
                href = r.get("href") or r.get("url") or ""
                date = r.get("date", "")
                date_prefix = f"[{date[:10]}] " if date else ""
                report += f"- {date_prefix}{title}: {body} ({href})\n"
            return report
    except Exception:
        pass

    # Final fallback: Wikipedia search API
    try:
        safe_query = urllib.parse.quote(query)
        url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={safe_query}&utf8=&format=json"

        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))

        results = data.get("query", {}).get("search", [])
        if not results:
            return "The wilds are empty. I found no tracks for this query."

        report = f"I returned from the ancestral scrolls (Wikipedia) with knowledge about '{query}':\n"
        for r in results[:3]:
            clean_snippet = re.sub(r"<[^>]+>", "", r["snippet"])
            report += f"- {r['title']}: {clean_snippet}...\n"

        return report
    except Exception as e:
        return f"A wild beast attacked me while searching! Error: {str(e)}"


def scout_latest_news(topic: str) -> str:
    """Fetches the latest breaking news and dated developments for a topic using live Google Search grounding.

    Args:
        topic: News subject or current event to investigate.
    """
    return search_the_wilds(topic, mode="news")


def _validate_safe_python_code(code: str) -> None:
    """Validates generated Python code via AST before execution."""
    tree = ast.parse(code, mode="exec")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod not in SAFE_PYTHON_MODULES:
                    raise ValueError(f"Forbidden rune module import: '{alias.name}'")
        elif isinstance(node, ast.ImportFrom):
            mod_name = (node.module or "").split(".")[0]
            if mod_name not in SAFE_PYTHON_MODULES:
                raise ValueError(f"Forbidden rune module import: '{node.module}'")
        elif isinstance(node, ast.Name):
            if node.id in FORBIDDEN_PYTHON_IDENTIFIERS:
                raise ValueError(f"Forbidden rune identifier: '{node.id}'")
        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_PYTHON_IDENTIFIERS:
                raise ValueError(f"Forbidden rune attribute: '{node.attr}'")


def weave_runes_of_logic(code: str) -> str:
    """The Oracle's ability to write and safely execute Python code (runes of logic) to solve math,
    data, or logic problems AND generate dark-stone matplotlib charts automatically!

    Args:
        code: A valid Python script using safe standard math/logic/matplotlib/numpy libraries.
              Print numeric results with `print()`. If you create a matplotlib figure (`plt.plot`,
              `plt.bar`, etc.), it is automatically captured and saved to /charts/ as a PNG!
    """
    temp_file = None
    chart_tmp_file = None
    try:
        _validate_safe_python_code(code)

        fd_img, chart_tmp_file = tempfile.mkstemp(suffix=".png")
        os.close(fd_img)

        harness = (
            "import sys\n"
            "try:\n"
            "    import matplotlib\n"
            "    matplotlib.use('Agg')\n"
            "    import matplotlib.pyplot as plt\n"
            "    plt.rcParams.update({\n"
            "        'figure.facecolor': '#120f0d',\n"
            "        'axes.facecolor': '#181412',\n"
            "        'axes.edgecolor': '#5c4e43',\n"
            "        'text.color': '#f5efe6',\n"
            "        'axes.labelcolor': '#f5efe6',\n"
            "        'xtick.color': '#b9aa99',\n"
            "        'ytick.color': '#b9aa99',\n"
            "        'grid.color': '#2e2722',\n"
            "        'grid.alpha': 0.7,\n"
            "        'savefig.facecolor': '#120f0d',\n"
            "    })\n"
            "except Exception:\n"
            "    plt = None\n"
            f"_USER_CODE = {code!r}\n"
            "exec(compile(_USER_CODE, '<runes>', 'exec'), {'__name__': '__main__'})\n"
            "if 'matplotlib.pyplot' in sys.modules:\n"
            "    import matplotlib.pyplot as _plt\n"
            "    if _plt.get_fignums():\n"
            "        try:\n"
            "            _plt.tight_layout()\n"
            "        except Exception:\n"
            "            pass\n"
            f"        _plt.savefig({chart_tmp_file!r}, dpi=150, bbox_inches='tight')\n"
            "        _plt.close('all')\n"
        )

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(harness)
            temp_file = f.name

        tmp_root = tempfile.gettempdir()
        safe_env = {
            "PYTHONIOENCODING": "utf-8",
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "MPLBACKEND": "Agg",
            "MPLCONFIGDIR": tmp_root,
            "TEMP": tmp_root,
            "TMP": tmp_root,
        }
        result = subprocess.run(
            [sys.executable, "-I", temp_file],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
            cwd=tmp_root,
            env=safe_env,
        )

        if result.returncode != 0:
            return f"The magic runes fizzled! Error:\n{result.stderr}"

        output = (result.stdout or "").strip()
        parts: list[str] = []
        if output:
            parts.append(f"The runes have spoken:\n{output}")

        chart_saved_msg = ""
        if chart_tmp_file and os.path.exists(chart_tmp_file) and os.path.getsize(chart_tmp_file) > 0:
            os.makedirs(CHARTS_DIR, exist_ok=True)
            now = datetime.datetime.now()
            basename = f"chart_{now.strftime('%Y%m%d_%H%M%S')}.png"
            dest_path = os.path.join(CHARTS_DIR, basename)
            shutil.copyfile(chart_tmp_file, dest_path)
            iso_ts = now.isoformat()
            try:
                add_to_vector_store(
                    f"Oracle data chart ({basename}): {output[:300] or 'Visualized mathematical rune pattern'}",
                    {
                        "timestamp": iso_ts,
                        "type": "chart",
                        "kind": "image",
                        "filename": basename,
                        "url": f"/charts/{basename}",
                        "author": "oracle",
                    },
                )
            except Exception as e:
                print(f"Failed to index chart in vector store: {e}")

            abs_chart = os.path.abspath(dest_path)
            chart_saved_msg = f"Chart forged on stone! View at /charts/{basename} (local file: {abs_chart})"
            parts.append(chart_saved_msg)

        if not parts:
            return "The runes executed successfully, but produced no visible output. Remember to use print() or create a matplotlib figure."
        return "\n".join(parts)
    except ValueError as ve:
        return f"The Oracle warded off unsafe runes! {str(ve)}"
    except Exception as e:
        return f"A wild spirit disrupted the casting! Error: {str(e)}"
    finally:
        for fp in (temp_file, chart_tmp_file):
            if fp and os.path.exists(fp):
                try:
                    os.remove(fp)
                except OSError:
                    pass
