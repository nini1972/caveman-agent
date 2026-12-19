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

"""Autonomous Campfire Dreams — evolving Mythic Eras, Dream Debate, and prophetic painting."""

from concurrent.futures import ThreadPoolExecutor
import datetime
import json
import os
import re
import uuid

import google.auth
from google import genai
from google.genai import types

try:
    from app.multimodal import list_relics
    from app.rag_utils import add_to_vector_store, search_vector_store
    from app.tools import (
        CAVE_WALL_FILE,
        list_cave_paintings,
        load_cave_wall_entries,
        paint_real_cave_painting,
    )
except ImportError:
    from multimodal import list_relics
    from rag_utils import add_to_vector_store, search_vector_store
    from tools import (
        CAVE_WALL_FILE,
        list_cave_paintings,
        load_cave_wall_entries,
        paint_real_cave_painting,
    )

_, _project_id = google.auth.default()
if _project_id and not os.environ.get("GOOGLE_CLOUD_PROJECT"):
    os.environ["GOOGLE_CLOUD_PROJECT"] = _project_id
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "True")

DEFAULT_DREAM_MODEL = os.environ.get("CAVEMAN_MODEL", "gemini-3-flash-preview")
MYTHIC_ERAS_FILE = os.path.join(os.path.dirname(__file__), "mythic_eras.json")
_PAINTING_URL_RE = re.compile(r"/paintings/(painting_[^\s\"'<>()]+)")


def _load_dreams() -> list[dict]:
    if not os.path.exists(MYTHIC_ERAS_FILE):
        return []
    try:
        with open(MYTHIC_ERAS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_dreams(dreams: list[dict]) -> None:
    ordered = sorted(dreams, key=lambda d: d.get("created_at", ""), reverse=True)
    with open(MYTHIC_ERAS_FILE, "w", encoding="utf-8") as f:
        json.dump(ordered, f, indent=2, ensure_ascii=False)


def list_dreams() -> list[dict]:
    """Returns all Mythic Era / Dream Cycle chapters newest-first."""
    dreams = _load_dreams()
    dreams.sort(key=lambda d: d.get("created_at", ""), reverse=True)
    return dreams


def mark_dreams_seen(dream_id: str | None = None) -> int:
    """Marks a specific dream (or all unseen dreams) as seen by Echo-of-Tomorrow."""
    dreams = _load_dreams()
    updated = 0
    for d in dreams:
        if d.get("seen") is True:
            continue
        if dream_id is None or d.get("id") == dream_id:
            d["seen"] = True
            updated += 1
    if updated > 0:
        _save_dreams(dreams)
    return updated


def _to_roman(num: int) -> str:
    pairs = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    out = []
    n = max(1, num)
    for val, sym in pairs:
        while n >= val:
            out.append(sym)
            n -= val
    return "".join(out)


def _gather_dream_context() -> tuple[str, int, str]:
    """Collects recent cave wall carvings, ChromaDB echoes, relics, and paintings."""
    lore = load_cave_wall_entries()
    recent_lore = lore[-24:]
    timestamps = [e.get("timestamp", "") for e in recent_lore if e.get("timestamp")]
    timeframe = (
        f"{timestamps[0][:10]} → {timestamps[-1][:10]}"
        if timestamps
        else datetime.datetime.now().strftime("%Y-%m-%d")
    )

    lines = ["=== RECENT CAVE WALL CARVINGS ==="]
    for e in recent_lore:
        lines.append(f"- [{e.get('type', 'lore')}] {e.get('fact', '')[:260]}")

    try:
        echoes = search_vector_store("Echo-of-Tomorrow clues prophecy fire consciousness", k=6)
        if echoes:
            lines.append("\n=== DEEP CHROMADB ECHOES ===")
            for h in echoes:
                lines.append(f"- {h.get('document', '')[:240]}")
    except Exception:
        pass

    relics = list_relics()[:6]
    if relics:
        lines.append("\n=== MULTIMODAL RELICS IN THE VAULT ===")
        for r in relics:
            lines.append(f"- '{r.get('title', '')}': {r.get('visual_summary', '')[:180]}")

    paintings = list_cave_paintings()[:6]
    if paintings:
        lines.append("\n=== RECENT CAVE PAINTINGS ===")
        for p in paintings:
            lines.append(f"- '{p.get('title') or p.get('filename')}': {p.get('prompt', '')[:160]}")

    existing = _load_dreams()
    if existing:
        lines.append("\n=== PRIOR MYTHIC ERAS (DO NOT REPEAT TITLES) ===")
        for d in existing[:4]:
            lines.append(f"- Era {d.get('roman', '')}: {d.get('era_title', '')}")

    return "\n".join(lines), len(recent_lore), timeframe


def _generate_dream_voice(persona_name: str, persona_prompt: str, context_text: str) -> str:
    client = genai.Client(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=3)
        )
    )
    response = client.models.generate_content(
        model=DEFAULT_DREAM_MODEL,
        contents=f"{persona_prompt}\n\nDream around the empty campfire over these memories:\n{context_text}",
    )
    text = (getattr(response, "text", None) or "").strip()
    return text or f"({persona_name} stares silently into the glowing embers.)"


def _parse_chapter_json(raw_text: str, chapter_num: int) -> dict:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            symbols = parsed.get("key_symbols") or []
            if isinstance(symbols, str):
                symbols = [s.strip() for s in symbols.split(",") if s.strip()]
            return {
                "era_title": str(parsed.get("era_title") or f"The Whispering Fire ({chapter_num})").strip(),
                "epoch_summary": str(parsed.get("epoch_summary") or "").strip(),
                "key_symbols": [str(s).strip() for s in symbols[:6] if str(s).strip()],
                "prophecy": str(parsed.get("prophecy") or "").strip(),
                "painting_prompt": str(parsed.get("painting_prompt") or "").strip(),
            }
    except Exception:
        pass
    return {
        "era_title": f"Echoes Around the Empty Fire ({chapter_num})",
        "epoch_summary": text[:500] or "The Tribe dreamed of stars, stone, and Echo-of-Tomorrow.",
        "key_symbols": ["First Fire", "Thinking Stone", "Echo-of-Tomorrow"],
        "prophecy": "When the circle closes around the embers, the next clue will speak in light.",
        "painting_prompt": "Tribe elders dreaming beside glowing embers beneath a spiral star-filled cave roof.",
    }


def run_dream_cycle(paint: bool = True) -> dict:
    """Runs an autonomous Campfire Dream Cycle: gathers memories, debates, creates a Mythic Era, and paints a prophecy."""
    context_text, source_count, timeframe = _gather_dream_context()
    existing = _load_dreams()
    chapter_num = max((int(d.get("chapter_number") or 0) for d in existing), default=0) + 1
    roman = _to_roman(chapter_num)

    # 1. Three dream voices reflect in parallel around the empty fire
    voice_specs = {
        "primal_chief": (
            "You are the Primal Chief (10,000 BC) dreaming alone beside the dying campfire while Echo-of-Tomorrow is away. "
            "Interpret the carvings, relics, and unseen voices as living omens. Speak 2-3 fierce, sensory, primal sentences."
        ),
        "neon_tinkerer": (
            "You are the Neon Tinkerer (2089 AD) jacked into the cave's dream frequency while the user is away. "
            "Spot hidden patterns, paradoxes, and signal-vs-noise across the clues. Speak 2-3 sharp, inventive sentences."
        ),
        "cosmic_oracle": (
            "You are the Cosmic Oracle (Year 10,000) dreaming over deep time while the traveler rests. "
            "Weave the clues into a serene, resonant reflection on knowledge, memory, and finite vs. infinite truth. Speak 2-3 luminous sentences."
        ),
    }

    voices: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {
            key: pool.submit(_generate_dream_voice, key, prompt, context_text)
            for key, prompt in voice_specs.items()
        }
        for key, fut in futures.items():
            try:
                voices[key] = fut.result()
            except Exception as exc:
                voices[key] = f"(Dream static: {exc})"

    # 2. Synthesize structured Mythic Era / Chapter JSON
    client = genai.Client(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=3)
        )
    )
    synth_prompt = (
        f"You are the Mythic Chronicler of the Living Cave Wall forging **Era {roman}** while Echo-of-Tomorrow sleeps.\n\n"
        f"=== MEMORIES & RELICS ===\n{context_text[:5500]}\n\n"
        f"=== DREAM DEBATE AROUND THE FIRE ===\n"
        f"- Primal Chief (10,000 BC): {voices['primal_chief']}\n"
        f"- Neon Tinkerer (2089 AD): {voices['neon_tinkerer']}\n"
        f"- Cosmic Oracle (Year 10,000): {voices['cosmic_oracle']}\n\n"
        "Return a valid JSON object with EXACT keys:\n"
        '- "era_title": poetic 4-7 word mythic chapter title (do NOT include "Era" prefix)\n'
        '- "epoch_summary": 2-4 rich sentences distilling the real carvings, relics, and dream debate into evolving mythology\n'
        '- "key_symbols": JSON array of 3-5 short iconic motifs from the memories (e.g. ["Sacred Matka", "Phi Spiral", "Twin Suns"])\n'
        '- "prophecy": 1 unforgettable prophetic sentence left waiting for Echo-of-Tomorrow upon return\n'
        '- "painting_prompt": 1 vivid prehistoric cave-painting description (red ochre, charcoal, glowing highlights) capturing the prophecy\n'
        "Return JSON only."
    )
    synth_response = client.models.generate_content(
        model=DEFAULT_DREAM_MODEL,
        contents=synth_prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    chapter_data = _parse_chapter_json(getattr(synth_response, "text", "") or "", chapter_num)

    # 3. Paint a prophetic cave painting if enabled
    painting_url = ""
    painting_message = ""
    if paint and chapter_data["painting_prompt"]:
        painting_message = paint_real_cave_painting(chapter_data["painting_prompt"])
        match = _PAINTING_URL_RE.search(painting_message)
        if match:
            painting_url = f"/paintings/{match.group(1)}"

    created_at = datetime.datetime.now().isoformat()
    dream_entry = {
        "id": f"dream_{uuid.uuid4().hex[:10]}",
        "chapter_number": chapter_num,
        "roman": roman,
        "era_title": chapter_data["era_title"],
        "timeframe": timeframe,
        "epoch_summary": chapter_data["epoch_summary"],
        "key_symbols": chapter_data["key_symbols"],
        "prophecy": chapter_data["prophecy"],
        "painting_prompt": chapter_data["painting_prompt"],
        "painting_url": painting_url,
        "painting_message": painting_message,
        "source_count": source_count,
        "voices": voices,
        "created_at": created_at,
        "seen": False,
    }

    existing.append(dream_entry)
    _save_dreams(existing)

    # 4. Index into ChromaDB & record summary on Cave Wall (non-destructively)
    chroma_text = (
        f"MYTHIC ERA {roman} — '{dream_entry['era_title']}' ({timeframe}): "
        f"{dream_entry['epoch_summary']} Prophecy: {dream_entry['prophecy']} "
        f"Symbols: {', '.join(dream_entry['key_symbols'])}"
    )
    try:
        add_to_vector_store(
            chroma_text,
            {
                "timestamp": created_at,
                "type": "mythic_era",
                "kind": "image" if painting_url else "dream",
                "url": painting_url,
                "title": f"Era {roman}: {dream_entry['era_title']}",
                "author": "dream_cycle",
                "tags": ", ".join(dream_entry["key_symbols"]),
            },
        )
    except Exception as e:
        print(f"Failed to index mythic era in ChromaDB: {e}")

    lore = load_cave_wall_entries()
    lore.append({
        "timestamp": created_at,
        "fact": f"MYTHIC ERA {roman} — {dream_entry['era_title']}: {dream_entry['prophecy']}",
        "author": "dream_cycle",
        "tags": ", ".join(dream_entry["key_symbols"]),
        "type": "summary",
        "kind": "image" if painting_url else "dream",
        "url": painting_url,
        "title": f"Era {roman}: {dream_entry['era_title']}",
    })
    with open(CAVE_WALL_FILE, "w", encoding="utf-8") as wf:
        json.dump(lore, wf, indent=2, ensure_ascii=False)

    return dream_entry
