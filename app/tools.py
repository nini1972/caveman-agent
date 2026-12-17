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
GALLERY_MANIFEST_FILE = os.path.join(PAINTINGS_DIR, "gallery.json")
DEFAULT_IMAGE_MODEL = os.environ.get("CAVEMAN_IMAGE_MODEL", "gemini-2.5-flash-image")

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


def search_the_wilds(query: str) -> str:
    """Uses the Scout's tracking skills to search the wild internet for current events and knowledge.

    Args:
        query: What to search for in the wilds.
    """
    # Primary: live DuckDuckGo web search
    try:
        from duckduckgo_search import DDGS

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with DDGS() as ddgs:
                ddg_results = list(ddgs.text(query, max_results=5))

        if ddg_results:
            report = f"I scouted the live wilds and found tracks for '{query}':\n"
            for r in ddg_results[:5]:
                title = r.get("title", "Untitled")
                body = r.get("body", "").strip()
                href = r.get("href", "")
                report += f"- {title}: {body} ({href})\n"
            return report
    except Exception:
        pass

    # Fallback: Wikipedia search API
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
    """The Oracle's ability to write and execute Python code (runes of logic) to solve math, data, or logic problems.

    Args:
        code: A valid Python script using safe standard math/logic libraries. It MUST print the final result using `print()`.
    """
    temp_file = None
    try:
        _validate_safe_python_code(code)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(code)
            temp_file = f.name

        safe_env = {
            "PYTHONIOENCODING": "utf-8",
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        }
        result = subprocess.run(
            [sys.executable, "-I", temp_file],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            cwd=tempfile.gettempdir(),
            env=safe_env,
        )

        if result.returncode == 0:
            output = result.stdout
            if not output.strip():
                return "The runes executed successfully, but produced no visible output. Remember to use print()."
            return f"The runes have spoken:\n{output}"
        return f"The magic runes fizzled! Error:\n{result.stderr}"
    except ValueError as ve:
        return f"The Oracle warded off unsafe runes! {str(ve)}"
    except Exception as e:
        return f"A wild spirit disrupted the casting! Error: {str(e)}"
    finally:
        if temp_file and os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except OSError:
                pass
