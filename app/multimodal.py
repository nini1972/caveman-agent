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

"""True Multimodal Cave Memory — artifact ingestion, Gemini Vision indexing, and recall."""

import datetime
import json
import os
import re
import uuid

import google.auth
from google import genai
from google.genai import types

try:
    from app.rag_utils import add_to_vector_store, search_vector_store
    from app.tools import (
        CAVE_WALL_FILE,
        PAINTINGS_DIR,
        _infer_timestamp_from_filename,
        _load_gallery_manifest,
        _save_gallery_manifest,
        list_cave_paintings,
        load_cave_wall_entries,
    )
except ImportError:
    from rag_utils import add_to_vector_store, search_vector_store
    from tools import (
        CAVE_WALL_FILE,
        PAINTINGS_DIR,
        _infer_timestamp_from_filename,
        _load_gallery_manifest,
        _save_gallery_manifest,
        list_cave_paintings,
        load_cave_wall_entries,
    )

_, _project_id = google.auth.default()
if _project_id and not os.environ.get("GOOGLE_CLOUD_PROJECT"):
    os.environ["GOOGLE_CLOUD_PROJECT"] = _project_id
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "True")

DEFAULT_VISION_MODEL = os.environ.get("CAVEMAN_VISION_MODEL", "gemini-3-flash-preview")

RELICS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "cave_relics"))
RELICS_MANIFEST_FILE = os.path.join(RELICS_DIR, "relics.json")

ALLOWED_RELIC_MIMES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "application/pdf": ".pdf",
    "text/plain": ".txt",
    "text/markdown": ".md",
    "application/json": ".json",
    "text/csv": ".csv",
}


def _normalize_mime(mime_type: str, filename: str = "") -> str:
    clean = (mime_type or "").split(";")[0].strip().lower()
    if clean in ALLOWED_RELIC_MIMES:
        return "image/jpeg" if clean == "image/jpg" else clean

    ext = os.path.splitext(filename or "")[1].lower()
    ext_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".pdf": "application/pdf",
        ".txt": "text/plain",
        ".md": "text/markdown",
        ".json": "application/json",
        ".csv": "text/csv",
    }
    if ext in ext_map:
        return ext_map[ext]

    raise ValueError(
        f"Unsupported relic type '{clean or ext or 'unknown'}'. "
        "Supported: PNG, JPG, WEBP, GIF, PDF, TXT, MD, JSON, CSV."
    )


def _classify_kind(mime_type: str) -> str:
    if mime_type.startswith("image/"):
        return "image"
    if mime_type == "application/pdf":
        return "pdf"
    return "document"


def _safe_filename(original_name: str, mime_type: str) -> str:
    base = os.path.basename((original_name or "").strip())
    stem, ext = os.path.splitext(base)
    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")[:48] or "artifact"
    default_ext = ALLOWED_RELIC_MIMES.get(mime_type, ".bin")
    safe_ext = ext.lower() if re.fullmatch(r"\.[A-Za-z0-9]{1,8}", ext) else default_ext
    if not safe_ext:
        safe_ext = default_ext
    return f"{safe_stem}{safe_ext}"


def _parse_vision_json(raw_text: str, fallback_title: str) -> dict[str, str]:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return {
                "title": str(parsed.get("title") or fallback_title).strip()[:120],
                "visual_summary": str(parsed.get("visual_summary") or "").strip(),
                "caveman_impression": str(parsed.get("caveman_impression") or "").strip(),
                "tags": str(parsed.get("tags") or "").strip(),
            }
    except Exception:
        pass
    return {
        "title": fallback_title,
        "visual_summary": text[:1000] or "A mysterious artifact preserved in the cave.",
        "caveman_impression": "Ug! Strange flat vision carry deep magic.",
        "tags": "artifact",
    }


def analyze_artifact_bytes(
    file_bytes: bytes,
    mime_type: str,
    filename: str = "",
) -> dict[str, str]:
    """Uses Gemini Vision/Multimodal to extract title, rich visual/text summary, and caveman reaction."""
    clean_mime = _normalize_mime(mime_type, filename)
    kind = _classify_kind(clean_mime)

    prompt = (
        f"Analyze this {kind} artifact (filename: '{filename or 'unknown'}') for the Cave Wall memory archive.\n"
        "Return a JSON object with exact string keys:\n"
        '- "title": a vivid 3-6 word title\n'
        '- "visual_summary": 2-4 rich factual sentences describing everything important seen or read '
        "(including visible text/OCR, diagrams, colors, symbols, or key document ideas)\n"
        '- "caveman_impression": 1 short playful prehistoric caveman reaction in Chief Grog\'s voice\n'
        '- "tags": 3-5 comma-separated lowercase keywords\n'
        "Return valid JSON only."
    )

    client = genai.Client(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=3)
        )
    )
    response = client.models.generate_content(
        model=DEFAULT_VISION_MODEL,
        contents=[
            types.Part.from_bytes(data=file_bytes, mime_type=clean_mime),
            prompt,
        ],
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    fallback_title = os.path.splitext(os.path.basename(filename or "Ancient Relic"))[0] or "Ancient Relic"
    return _parse_vision_json(getattr(response, "text", "") or "", fallback_title)


def _load_relics_manifest() -> list[dict]:
    if not os.path.exists(RELICS_MANIFEST_FILE):
        return []
    try:
        with open(RELICS_MANIFEST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_relics_manifest(entries: list[dict]) -> None:
    os.makedirs(RELICS_DIR, exist_ok=True)
    ordered = sorted(entries, key=lambda item: item.get("created_at", ""), reverse=True)
    with open(RELICS_MANIFEST_FILE, "w", encoding="utf-8") as f:
        json.dump(ordered, f, indent=2, ensure_ascii=False)


def list_relics() -> list[dict]:
    """Lists all uploaded multimodal relics whose files still exist on disk (newest-first)."""
    if not os.path.exists(RELICS_DIR):
        return []
    entries = _load_relics_manifest()
    valid = [
        entry
        for entry in entries
        if isinstance(entry, dict)
        and entry.get("filename")
        and os.path.exists(os.path.join(RELICS_DIR, entry["filename"]))
    ]
    valid.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return valid


def get_relic_with_bytes(relic_id_or_filename: str) -> tuple[bytes, str, dict] | None:
    """Loads a stored relic's raw bytes, MIME type, and metadata by ID or filename."""
    target = (relic_id_or_filename or "").strip()
    if not target:
        return None
    for relic in list_relics():
        if relic.get("id") == target or relic.get("filename") == target:
            path = os.path.join(RELICS_DIR, relic["filename"])
            if os.path.exists(path):
                with open(path, "rb") as f:
                    return f.read(), relic.get("mime_type", "application/octet-stream"), relic
    return None


def ingest_relic(
    file_bytes: bytes,
    filename: str,
    mime_type: str,
    user_note: str = "",
) -> dict:
    """Saves, visually analyzes, indexes in ChromaDB, and records a multimodal relic on the Cave Wall."""
    if not file_bytes:
        raise ValueError("Uploaded relic file is empty.")

    clean_mime = _normalize_mime(mime_type, filename)
    kind = _classify_kind(clean_mime)
    safe_name = _safe_filename(filename, clean_mime)

    now = datetime.datetime.now()
    ts_compact = now.strftime("%Y%m%d_%H%M%S")
    created_at = now.isoformat()
    relic_id = f"relic_{uuid.uuid4().hex[:10]}"
    saved_name = f"relic_{ts_compact}_{safe_name}"

    os.makedirs(RELICS_DIR, exist_ok=True)
    saved_path = os.path.join(RELICS_DIR, saved_name)
    with open(saved_path, "wb") as f:
        f.write(file_bytes)

    analysis = analyze_artifact_bytes(file_bytes, clean_mime, filename or saved_name)
    url = f"/relics/{saved_name}"

    relic = {
        "id": relic_id,
        "filename": saved_name,
        "original_name": os.path.basename(filename or saved_name),
        "mime_type": clean_mime,
        "kind": kind,
        "url": url,
        "title": analysis["title"],
        "visual_summary": analysis["visual_summary"],
        "caveman_impression": analysis["caveman_impression"],
        "tags": analysis["tags"],
        "user_note": user_note.strip(),
        "created_at": created_at,
    }

    entries = _load_relics_manifest()
    entries.append(relic)
    _save_relics_manifest(entries)

    searchable_text = (
        f"Multimodal Relic '{relic['title']}' ({kind}, {relic['original_name']}): "
        f"{relic['visual_summary']} "
        f"Tribe impression: {relic['caveman_impression']}"
    )
    if relic["user_note"]:
        searchable_text += f" Note: {relic['user_note']}"

    try:
        add_to_vector_store(
            searchable_text,
            {
                "timestamp": created_at,
                "type": "relic",
                "kind": kind,
                "filename": saved_name,
                "url": url,
                "title": relic["title"],
                "author": "echo_of_tomorrow",
                "tags": relic["tags"],
            },
        )
    except Exception as e:
        print(f"Failed to index relic in vector store: {e}")

    # Also record in cave_wall.json so it appears in the Chronicle timeline with thumbnail
    lore = load_cave_wall_entries()
    lore.append({
        "timestamp": created_at,
        "fact": f"Relic '{relic['title']}' ({kind}): {relic['visual_summary']}",
        "author": "echo_of_tomorrow",
        "tags": relic["tags"],
        "type": "relic",
        "kind": kind,
        "url": url,
        "title": relic["title"],
    })
    with open(CAVE_WALL_FILE, "w", encoding="utf-8") as wf:
        json.dump(lore, wf, indent=2, ensure_ascii=False)

    return relic


def index_existing_paintings() -> dict:
    """Runs Gemini Vision over unindexed paintings in cave_paintings/ and stores them in ChromaDB."""
    if not os.path.exists(PAINTINGS_DIR):
        return {"indexed_count": 0, "skipped_count": 0, "total_paintings": 0, "paintings": []}

    manifest = _load_gallery_manifest()
    valid_exts = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
    indexed_count = 0
    skipped_count = 0

    for fname in sorted(os.listdir(PAINTINGS_DIR)):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in valid_exts:
            continue
        existing = manifest.get(fname, {})
        if existing.get("visual_indexed") is True:
            skipped_count += 1
            continue

        full_path = os.path.join(PAINTINGS_DIR, fname)
        with open(full_path, "rb") as f:
            img_bytes = f.read()

        mime_type = valid_exts[ext]
        analysis = analyze_artifact_bytes(img_bytes, mime_type, fname)
        created_at = existing.get("created_at") or _infer_timestamp_from_filename(fname, full_path)
        existing_prompt = existing.get("prompt", "")
        if not existing_prompt or existing_prompt == "Ancient vision preserved on cave stone.":
            prompt_text = analysis["visual_summary"] or analysis["title"]
        else:
            prompt_text = existing_prompt

        url = f"/paintings/{fname}"
        manifest[fname] = {
            **existing,
            "filename": fname,
            "prompt": prompt_text,
            "created_at": created_at,
            "url": url,
            "title": analysis["title"],
            "visual_summary": analysis["visual_summary"],
            "caveman_impression": analysis["caveman_impression"],
            "tags": analysis["tags"],
            "visual_indexed": True,
        }

        searchable_text = (
            f"Cave Painting '{analysis['title']}' ({fname}): {analysis['visual_summary']} "
            f"Original theme: {prompt_text}. Tribe impression: {analysis['caveman_impression']}"
        )
        try:
            add_to_vector_store(
                searchable_text,
                {
                    "timestamp": created_at,
                    "type": "painting",
                    "kind": "image",
                    "filename": fname,
                    "url": url,
                    "title": analysis["title"],
                    "author": "cave_painter",
                    "tags": analysis["tags"],
                },
            )
        except Exception as e:
            print(f"Failed to index cave painting {fname}: {e}")

        indexed_count += 1

    if indexed_count > 0:
        _save_gallery_manifest(manifest)

    paintings = list_cave_paintings()
    return {
        "indexed_count": indexed_count,
        "skipped_count": skipped_count,
        "total_paintings": len(paintings),
        "paintings": paintings,
    }


def inspect_cave_artifact(query_or_filename: str) -> str:
    """Recalls or visually inspects a cave painting or uploaded relic (image/PDF) from Cave Memory.

    Args:
        query_or_filename: A filename (e.g. 'painting_20260502_181853.jpg') or descriptive search query.
    """
    needle = (query_or_filename or "").strip()
    if not needle:
        return "Specify a relic title, filename, or visual description to inspect."

    needle_lower = needle.lower()

    # 1. Exact or partial match on paintings or relics
    for painting in list_cave_paintings():
        fname = painting.get("filename", "")
        title = painting.get("title", "")
        if needle_lower in fname.lower() or (title and needle_lower in title.lower()):
            if not painting.get("visual_summary"):
                full_path = os.path.join(PAINTINGS_DIR, fname)
                if os.path.exists(full_path):
                    ext = os.path.splitext(fname)[1].lower()
                    mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
                    with open(full_path, "rb") as f:
                        analysis = analyze_artifact_bytes(f.read(), mime, fname)
                    return (
                        f"Cave Painting '{analysis['title']}' ({painting['url']}):\n"
                        f"Visual Summary: {analysis['visual_summary']}\n"
                        f"Tribe Impression: {analysis['caveman_impression']}"
                    )
            return (
                f"Cave Painting '{title or fname}' ({painting['url']}):\n"
                f"Theme: {painting.get('prompt', '')}\n"
                f"Visual Summary: {painting.get('visual_summary', painting.get('prompt', ''))}\n"
                f"Tribe Impression: {painting.get('caveman_impression', '')}"
            )

    for relic in list_relics():
        fname = relic.get("filename", "")
        orig = relic.get("original_name", "")
        title = relic.get("title", "")
        if (
            needle_lower in fname.lower()
            or needle_lower in orig.lower()
            or needle_lower in title.lower()
        ):
            return (
                f"Cave Relic '{title}' ({relic['kind']}, {relic['url']}):\n"
                f"Visual/Content Summary: {relic.get('visual_summary', '')}\n"
                f"Tribe Impression: {relic.get('caveman_impression', '')}"
            )

    # 2. Semantic fallback across ChromaDB
    try:
        hits = search_vector_store(needle, k=6)
        visual_hits = [
            h for h in hits if (h.get("metadata") or {}).get("type") in ("painting", "relic")
        ]
        chosen = visual_hits or hits[:4]
        if chosen:
            lines = [f"Multimodal Cave Memory matches for '{needle}':"]
            for h in chosen:
                meta = h.get("metadata") or {}
                url = meta.get("url", "")
                prefix = f"[{url}] " if url else ""
                lines.append(f"- {prefix}{h.get('document', '')}")
            return "\n".join(lines)
    except Exception as e:
        return f"Failed to inspect cave memory: {str(e)}"

    return f"No cave painting or relic matched '{needle}'."
