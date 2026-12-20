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

"""The Living Cave Wall — FastAPI + SSE server for Oracle, Tribe, and Council of Epochs."""

import asyncio
import io
import json
import os
import re
import sys
import urllib.parse
from typing import Any, Literal, Optional

# Ensure project root is importable when invoked directly (`python app/web_server.py`)
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

if sys.platform == "win32":
    if hasattr(sys.stdout, "buffer") and not isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    if hasattr(sys.stderr, "buffer") and not isinstance(sys.stderr, io.TextIOWrapper):
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, Field

from app.agent import oracle, summarize_ancient_lore
from app.council import council_of_epochs
from app.dreams import list_dreams, mark_dreams_seen, run_dream_cycle
from app.multimodal import (
    RELICS_DIR,
    get_relic_with_bytes,
    index_existing_paintings,
    ingest_relic,
    list_relics,
)
from app.omens_mcp_server import (
    read_cave_chronicle_pulse,
    read_daily_sky_and_time,
    read_github_omens,
    read_workspace_omens,
)
from app.rag_utils import get_vector_store_count, search_vector_store
from app.tools import (
    CHARTS_DIR,
    PAINTINGS_DIR,
    carve_on_cave_wall,
    list_cave_paintings,
    list_charts,
    load_cave_wall_entries,
    paint_real_cave_painting,
)
from app.voice import DEFAULT_TTS_MODEL, VOICE_PROFILES, synthesize_speech, transcribe_speech

FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")
os.makedirs(PAINTINGS_DIR, exist_ok=True)
os.makedirs(CHARTS_DIR, exist_ok=True)
os.makedirs(RELICS_DIR, exist_ok=True)
os.makedirs(FRONTEND_DIR, exist_ok=True)

AGENT_ROSTER = [
    {
        "name": "oracle",
        "title": "The Oracle",
        "era": "Year 10,000",
        "role": "Root Transcendent Synthesizer",
        "color": "cyan",
        "icon": "🔮",
    },
    {
        "name": "tribe_chief",
        "title": "Tribe Chief",
        "era": "10,000 BC",
        "role": "Keeper of Fire & Cave Wall",
        "color": "amber",
        "icon": "🔥",
    },
    {
        "name": "tribe_scout",
        "title": "Tribe Scout",
        "era": "Living Wilds",
        "role": "Grounded Web & News",
        "color": "emerald",
        "icon": "🏹",
    },
    {
        "name": "omen_seer",
        "title": "Omen Seer",
        "era": "MCP Bridge",
        "role": "Real-World Omens Seer",
        "color": "violet",
        "icon": "🧿",
    },
    {
        "name": "caveman_compressor",
        "title": "Compressor",
        "era": "Stone Age",
        "role": "Terse Technical Grunts",
        "color": "stone",
        "icon": "🪨",
    },
    {
        "name": "cave_painter",
        "title": "Cave Painter",
        "era": "Ochre Wall",
        "role": "Glyphs & Gemini Image Artist",
        "color": "ochre",
        "icon": "🎨",
    },
    {
        "name": "primal_chief",
        "title": "Primal Chief",
        "era": "10,000 BC",
        "role": "Council Voice of Stone",
        "color": "amber",
        "icon": "🦴",
    },
    {
        "name": "neon_tinkerer",
        "title": "Neon Tinkerer",
        "era": "2089 AD",
        "role": "Cyberpunk Street Engineer",
        "color": "magenta",
        "icon": "⚡",
    },
    {
        "name": "cosmic_oracle",
        "title": "Cosmic Oracle",
        "era": "Year 10,000",
        "role": "Council Voice of Starlight",
        "color": "cyan",
        "icon": "🌌",
    },
    {
        "name": "council_moderator",
        "title": "Timekeeper",
        "era": "Chronos Loop",
        "role": "Debate Challenger",
        "color": "violet",
        "icon": "⏳",
    },
    {
        "name": "council_synthesizer",
        "title": "Eternal Voice",
        "era": "All Timelines",
        "role": "Grand Verdict Weaver",
        "color": "gold",
        "icon": "✨",
    },
]

PAINTING_URL_RE = re.compile(r"/paintings/(painting_[^\s\"'<>()]+)")
PAINTING_FILE_RE = re.compile(r"(painting_\d{8}_\d{6}\.(?:jpg|jpeg|png|webp))", re.IGNORECASE)
CHART_URL_RE = re.compile(r"/charts/(chart_[^\s\"'<>()]+)")
CHART_FILE_RE = re.compile(r"(chart_\d{8}_\d{6}\.(?:png|jpg|jpeg|webp))", re.IGNORECASE)

web_app = FastAPI(title="The Living Cave Wall — Oracle & Council of Epochs")

session_service = InMemorySessionService()
oracle_runner = Runner(
    agent=oracle,
    session_service=session_service,
    app_name="living_cave_oracle",
)
council_runner = Runner(
    agent=council_of_epochs,
    session_service=session_service,
    app_name="living_cave_council",
)

web_app.mount("/paintings", StaticFiles(directory=PAINTINGS_DIR), name="paintings")
web_app.mount("/charts", StaticFiles(directory=CHARTS_DIR), name="charts")
web_app.mount("/relics", StaticFiles(directory=RELICS_DIR), name="relics")
web_app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


class LoreCreateRequest(BaseModel):
    fact: str = Field(..., min_length=1, max_length=2000)
    author: str = Field(default="echo_of_tomorrow", max_length=100)
    tags: str = Field(default="manual", max_length=200)


class PaintingGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=1000)


class ChatStreamRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)
    mode: Literal["oracle", "council"] = "oracle"
    session_id: Optional[str] = None
    user_id: str = "echo_of_tomorrow"
    spoken: bool = False
    relic_id: Optional[str] = None


class VoiceSpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=6000)
    speaker: str = Field(default="oracle", max_length=60)


class DreamRunRequest(BaseModel):
    paint: bool = True


class DreamSeenRequest(BaseModel):
    dream_id: Optional[str] = None


def _extract_painting_url(text: str) -> Optional[str]:
    if not text:
        return None
    m = PAINTING_URL_RE.search(text)
    if m:
        return f"/paintings/{m.group(1)}"
    m2 = PAINTING_FILE_RE.search(text)
    if m2:
        return f"/paintings/{m2.group(1)}"
    return None


def _extract_chart_url(text: str) -> Optional[str]:
    if not text:
        return None
    m = CHART_URL_RE.search(text)
    if m:
        return f"/charts/{m.group(1)}"
    m2 = CHART_FILE_RE.search(text)
    if m2:
        return f"/charts/{m2.group(1)}"
    return None


def _format_sse(event_name: str, payload: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


def _stringify_response(response_obj: Any) -> str:
    if isinstance(response_obj, str):
        return response_obj
    if isinstance(response_obj, dict):
        if "result" in response_obj and len(response_obj) == 1:
            return str(response_obj["result"])
        return json.dumps(response_obj, ensure_ascii=False, default=str)
    return str(response_obj)


@web_app.get("/")
async def serve_index() -> FileResponse:
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(status_code=404, detail="Living Cave Wall frontend not found.")
    return FileResponse(index_path)


@web_app.get("/api/status")
async def get_status() -> dict[str, Any]:
    lore_entries = load_cave_wall_entries()
    paintings = list_cave_paintings()
    try:
        vector_count = get_vector_store_count()
    except Exception:
        vector_count = 0

    dreams = list_dreams()
    unseen_dreams = sum(1 for d in dreams if not d.get("seen"))
    return {
        "status": "awake",
        "modes": ["oracle", "council"],
        "lore_count": len(lore_entries),
        "vector_count": vector_count,
        "painting_count": len(paintings),
        "chart_count": len(list_charts()),
        "relic_count": len(list_relics()),
        "dream_count": len(dreams),
        "unseen_dreams": unseen_dreams,
        "mcp_connected": True,
        "voice_enabled": True,
        "tts_model": DEFAULT_TTS_MODEL,
        "agents": AGENT_ROSTER,
    }


@web_app.get("/api/lore")
async def get_lore(q: str = Query(default="")) -> dict[str, Any]:
    query = q.strip()
    if query:
        try:
            results = await asyncio.to_thread(search_vector_store, query, 12)
            entries = []
            for res in results:
                meta = res.get("metadata") or {}
                dist = float(res.get("distance") or 0.0)
                entries.append({
                    "fact": res.get("document", ""),
                    "distance": round(dist, 4),
                    "similarity": round(max(0.0, 1.0 - dist), 3),
                    "timestamp": meta.get("timestamp", ""),
                    "author": meta.get("author", "ancients"),
                    "tags": meta.get("tags", ""),
                    "type": meta.get("type", "lore"),
                    "url": meta.get("url", ""),
                    "kind": meta.get("kind", ""),
                    "title": meta.get("title", ""),
                })
            return {"mode": "semantic", "query": query, "entries": entries}
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Semantic search failed: {e}")

    entries = load_cave_wall_entries()
    entries_desc = list(reversed(entries))
    return {"mode": "chronicle", "query": "", "entries": entries_desc}


@web_app.post("/api/lore")
async def create_lore(payload: LoreCreateRequest) -> dict[str, Any]:
    fact = payload.fact.strip()
    if not fact:
        raise HTTPException(status_code=400, detail="Lore fact cannot be empty.")
    message = await asyncio.to_thread(
        carve_on_cave_wall,
        fact,
        payload.author.strip() or "echo_of_tomorrow",
        payload.tags.strip(),
    )
    entries = load_cave_wall_entries()
    return {
        "message": message,
        "entry": entries[-1] if entries else {"fact": fact},
        "lore_count": len(entries),
    }


@web_app.post("/api/lore/compact")
async def compact_lore() -> dict[str, Any]:
    message = await asyncio.to_thread(summarize_ancient_lore)
    entries = load_cave_wall_entries()
    return {
        "message": message,
        "lore_count": len(entries),
    }


@web_app.get("/api/paintings")
async def get_paintings() -> dict[str, Any]:
    return {"paintings": list_cave_paintings()}


@web_app.post("/api/paintings/generate")
async def generate_painting(payload: PaintingGenerateRequest) -> dict[str, Any]:
    prompt = payload.prompt.strip()
    if len(prompt) < 3:
        raise HTTPException(status_code=400, detail="Painting prompt is too short.")
    message = await asyncio.to_thread(paint_real_cave_painting, prompt)
    paintings = list_cave_paintings()
    return {
        "message": message,
        "painting_url": _extract_painting_url(message),
        "paintings": paintings,
    }


@web_app.post("/api/paintings/index")
async def index_paintings_endpoint() -> dict[str, Any]:
    try:
        result = await asyncio.to_thread(index_existing_paintings)
        return {
            **result,
            "vector_count": get_vector_store_count(),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Painting vision indexing failed: {exc}")


@web_app.get("/api/relics")
async def get_relics() -> dict[str, Any]:
    return {"relics": list_relics()}


@web_app.post("/api/relics/upload")
async def upload_relic(request: Request) -> dict[str, Any]:
    file_bytes = await request.body()
    if len(file_bytes) < 10:
        raise HTTPException(status_code=400, detail="Uploaded artifact is empty or too small.")
    if len(file_bytes) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Artifact exceeds 20 MB limit.")

    mime_type = request.headers.get("content-type", "application/octet-stream")
    raw_name = request.headers.get("x-filename", "relic.bin")
    raw_note = request.headers.get("x-user-note", "")
    filename = urllib.parse.unquote(raw_name)
    user_note = urllib.parse.unquote(raw_note)

    try:
        relic = await asyncio.to_thread(ingest_relic, file_bytes, filename, mime_type, user_note)
        return {
            "relic": relic,
            "lore_count": len(load_cave_wall_entries()),
            "vector_count": get_vector_store_count(),
            "relic_count": len(list_relics()),
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Relic ingestion failed: {exc}")


@web_app.get("/api/dreams")
async def get_dreams() -> dict[str, Any]:
    dreams = list_dreams()
    unseen = [d for d in dreams if not d.get("seen")]
    return {
        "dreams": dreams,
        "unseen_count": len(unseen),
        "latest_unseen": unseen[0] if unseen else None,
    }


@web_app.post("/api/dreams/run")
async def trigger_dream_cycle(payload: DreamRunRequest = DreamRunRequest()) -> dict[str, Any]:
    try:
        dream = await asyncio.to_thread(run_dream_cycle, payload.paint)
        dreams = list_dreams()
        unseen_count = sum(1 for d in dreams if not d.get("seen"))
        return {
            "dream": dream,
            "dream_count": len(dreams),
            "unseen_count": unseen_count,
            "lore_count": len(load_cave_wall_entries()),
            "vector_count": get_vector_store_count(),
            "painting_count": len(list_cave_paintings()),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Dream Cycle failed: {exc}")


@web_app.post("/api/dreams/mark-seen")
async def mark_seen_endpoint(payload: DreamSeenRequest = DreamSeenRequest()) -> dict[str, Any]:
    updated = mark_dreams_seen(payload.dream_id)
    dreams = list_dreams()
    unseen_count = sum(1 for d in dreams if not d.get("seen"))
    return {"updated": updated, "unseen_count": unseen_count}


@web_app.get("/api/charts")
async def get_charts() -> dict[str, Any]:
    return {"charts": list_charts()}


@web_app.get("/api/omens")
async def get_omens() -> dict[str, Any]:
    sky, github, workspace, cave = await asyncio.gather(
        asyncio.to_thread(read_daily_sky_and_time),
        asyncio.to_thread(read_github_omens, 5),
        asyncio.to_thread(read_workspace_omens),
        asyncio.to_thread(read_cave_chronicle_pulse),
    )
    return {"sky": sky, "github": github, "workspace": workspace, "cave": cave}


@web_app.get("/api/voice/profiles")
async def get_voice_profiles() -> dict[str, Any]:
    return {
        "model": DEFAULT_TTS_MODEL,
        "profiles": {
            key: {"voice_name": val["voice_name"], "label": val["label"]}
            for key, val in VOICE_PROFILES.items()
        },
    }


@web_app.post("/api/voice/speak")
async def speak_voice(payload: VoiceSpeakRequest) -> Response:
    try:
        audio_bytes, mime_type = await asyncio.to_thread(
            synthesize_speech,
            payload.text,
            payload.speaker,
        )
        return Response(
            content=audio_bytes,
            media_type=mime_type,
            headers={"Cache-Control": "no-store"},
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Voice synthesis failed: {exc}")


@web_app.post("/api/voice/transcribe")
async def transcribe_voice(request: Request) -> dict[str, str]:
    audio_bytes = await request.body()
    if len(audio_bytes) < 100:
        raise HTTPException(status_code=400, detail="Recording too short or empty.")
    if len(audio_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Recording exceeds 15 MB limit.")

    mime_type = request.headers.get("content-type", "audio/webm")
    try:
        text = await asyncio.to_thread(transcribe_speech, audio_bytes, mime_type)
        return {"text": text}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Voice transcription failed: {exc}")


@web_app.post("/api/chat/stream")
async def chat_stream(payload: ChatStreamRequest) -> StreamingResponse:
    user_text = payload.message.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    runner = council_runner if payload.mode == "council" else oracle_runner
    app_name = runner.app_name
    user_id = payload.user_id.strip() or "echo_of_tomorrow"

    session = None
    if payload.session_id:
        session = await session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=payload.session_id,
        )
    if session is None:
        session = await session_service.create_session(
            app_name=app_name,
            user_id=user_id,
        )

    session_id = session.id
    prompt_text = (
        "[A disembodied human voice echoes through the cave out of thin air — no body is visible "
        "beside the fire! The Tribe Chief hears the voice directly from the empty air.]\n\n"
        + user_text
        if payload.spoken
        else user_text
    )

    parts: list[types.Part] = []
    if payload.relic_id:
        relic_bundle = get_relic_with_bytes(payload.relic_id)
        if relic_bundle:
            relic_bytes, relic_mime, relic_meta = relic_bundle
            parts.append(types.Part.from_bytes(data=relic_bytes, mime_type=relic_mime))
            prompt_text = (
                f"[Echo-of-Tomorrow presents a multimodal {relic_meta.get('kind', 'artifact')} relic "
                f"titled '{relic_meta.get('title', '')}' ({relic_meta.get('url', '')}). "
                f"Initial visual/content reading: {relic_meta.get('visual_summary', '')}]\n\n"
                + prompt_text
            )

    parts.append(types.Part.from_text(text=prompt_text))
    content = types.Content(
        role="user",
        parts=parts,
    )

    async def event_generator():
        yield _format_sse("session", {"session_id": session_id, "mode": payload.mode})

        try:
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=content,
            ):
                author = getattr(event, "author", None) or payload.mode
                yield _format_sse("agent_active", {"author": author})

                is_final = False
                if hasattr(event, "is_final_response") and callable(event.is_final_response):
                    is_final = bool(event.is_final_response())

                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if getattr(part, "function_call", None):
                            fc = part.function_call
                            yield _format_sse(
                                "tool_call",
                                {
                                    "author": author,
                                    "tool_name": fc.name,
                                    "args": dict(fc.args) if fc.args else {},
                                },
                            )
                        elif getattr(part, "function_response", None):
                            fr = part.function_response
                            preview = _stringify_response(fr.response)
                            painting_url = _extract_painting_url(preview)
                            chart_url = _extract_chart_url(preview)
                            tool_payload: dict[str, Any] = {
                                "author": author,
                                "tool_name": fr.name,
                                "preview": preview[:500],
                                "painting_url": painting_url,
                                "chart_url": chart_url,
                            }
                            if fr.name == "tribe_chief":
                                tool_payload["full_text"] = preview[:4000]
                            yield _format_sse("tool_result", tool_payload)
                        elif getattr(part, "text", None):
                            text_val = part.text
                            painting_url = _extract_painting_url(text_val)
                            chart_url = _extract_chart_url(text_val)
                            yield _format_sse(
                                "agent_message",
                                {
                                    "author": author,
                                    "text": text_val,
                                    "is_final": is_final,
                                    "painting_url": painting_url,
                                    "chart_url": chart_url,
                                },
                            )

            lore_count = len(load_cave_wall_entries())
            painting_count = len(list_cave_paintings())
            relic_count = len(list_relics())
            yield _format_sse(
                "done",
                {
                    "session_id": session_id,
                    "mode": payload.mode,
                    "lore_count": lore_count,
                    "painting_count": painting_count,
                    "relic_count": relic_count,
                },
            )
        except Exception as exc:
            yield _format_sse("error", {"message": str(exc)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("app.web_server:web_app", host="127.0.0.1", port=port, reload=False)
