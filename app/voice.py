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

"""Voices Around the Campfire — Gemini TTS synthesis and WAV formatting."""

from collections import OrderedDict
import base64
import io
import os
import re
import threading
import wave

import google.auth
from google import genai
from google.genai import types

_, _project_id = google.auth.default()
if _project_id and not os.environ.get("GOOGLE_CLOUD_PROJECT"):
    os.environ["GOOGLE_CLOUD_PROJECT"] = _project_id
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "True")

DEFAULT_TTS_MODEL = os.environ.get("CAVEMAN_TTS_MODEL", "gemini-2.5-flash-tts")
DEFAULT_STT_MODEL = os.environ.get("CAVEMAN_STT_MODEL", "gemini-3-flash-preview")

VOICE_PROFILES: dict[str, dict[str, str]] = {
    "tribe_chief": {
        "voice_name": "Fenrir",
        "label": "Tribe Chief (10,000 BC)",
        "style": (
            "Speak as a deep, gravelly, commanding prehistoric tribal chief beside a crackling cave fire, "
            "with primal gravity and dramatic pauses:"
        ),
    },
    "primal_chief": {
        "voice_name": "Fenrir",
        "label": "Primal Chief (10,000 BC)",
        "style": (
            "Speak as a fierce, gravelly ancient elder of stone and first fire:"
        ),
    },
    "oracle": {
        "voice_name": "Aoede",
        "label": "The Oracle (Year 10,000)",
        "style": (
            "Speak as a calm, serene, luminous far-future Oracle with poised cosmic cadence:"
        ),
    },
    "cosmic_oracle": {
        "voice_name": "Aoede",
        "label": "Cosmic Oracle (Year 10,000)",
        "style": (
            "Speak as a serene, profound far-future cosmic intelligence:"
        ),
    },
    "neon_tinkerer": {
        "voice_name": "Puck",
        "label": "Neon Tinkerer (2089 AD)",
        "style": (
            "Speak as a sharp, witty, energetic streetwise cyberpunk engineer from 2089:"
        ),
    },
    "council_moderator": {
        "voice_name": "Charon",
        "label": "Chronos Timekeeper",
        "style": (
            "Speak as a crisp, mysterious, resonant Timekeeper moderating a clash across millennia:"
        ),
    },
    "council_synthesizer": {
        "voice_name": "Kore",
        "label": "Eternal Council Voice",
        "style": (
            "Speak as a grand, resonant mythic storyteller uniting three epochs into one verdict:"
        ),
    },
    "tribe_scout": {
        "voice_name": "Orus",
        "label": "Tribe Scout",
        "style": (
            "Speak as an alert, brisk wilderness tracker returning to camp with urgent news:"
        ),
    },
    "caveman_compressor": {
        "voice_name": "Fenrir",
        "label": "Caveman Compressor",
        "style": (
            "Speak in ultra-short, punchy prehistoric grunts:"
        ),
    },
    "cave_painter": {
        "voice_name": "Kore",
        "label": "Cave Painter",
        "style": (
            "Speak as a dreamy, expressive ancient wall artist:"
        ),
    },
}

_AUDIO_CACHE_MAX = 40
_audio_cache: OrderedDict[tuple[str, str], tuple[bytes, str]] = OrderedDict()
_cache_lock = threading.Lock()


def clean_text_for_speech(text: str, max_chars: int = 1800) -> str:
    """Strips markdown, code blocks, URLs, and excess symbols for natural TTS narration."""
    if not text:
        return ""

    cleaned = re.sub(r"```[\s\S]*?```", " the runes of logic ", text)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    cleaned = re.sub(r"/paintings/\S+", "", cleaned)
    cleaned = re.sub(r"^#{1,6}\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = cleaned.replace("**", "").replace("__", "").replace("*", "").replace("~", "")
    # Remove non-ASCII decorative symbols/emojis while preserving accented Latin letters & punctuation
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if len(cleaned) <= max_chars:
        return cleaned

    slice_part = cleaned[:max_chars]
    last_end = max(slice_part.rfind("."), slice_part.rfind("!"), slice_part.rfind("?"))
    if last_end > max_chars // 2:
        return slice_part[: last_end + 1].strip()
    last_space = slice_part.rfind(" ")
    if last_space > 0:
        return slice_part[:last_space].strip() + "..."
    return slice_part.strip()


def pcm_to_wav(
    pcm_bytes: bytes,
    sample_rate: int = 24000,
    channels: int = 1,
    sampwidth: int = 2,
) -> bytes:
    """Wraps raw linear PCM bytes into a standard RIFF WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _extract_sample_rate(mime_type: str, default: int = 24000) -> int:
    match = re.search(r"rate=(\d+)", mime_type or "", re.IGNORECASE)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            pass
    return default


def synthesize_speech(text: str, speaker: str = "oracle") -> tuple[bytes, str]:
    """Synthesizes spoken audio for a cave persona using Gemini TTS with LRU caching."""
    speaker_key = speaker if speaker in VOICE_PROFILES else "oracle"
    profile = VOICE_PROFILES[speaker_key]

    cleaned = clean_text_for_speech(text)
    if not cleaned:
        raise ValueError("No speakable text provided.")

    cache_key = (speaker_key, cleaned)
    with _cache_lock:
        if cache_key in _audio_cache:
            _audio_cache.move_to_end(cache_key)
            return _audio_cache[cache_key]

    client = genai.Client(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=3)
        )
    )
    prompt = f"{profile['style']}\n\n{cleaned}"
    response = client.models.generate_content(
        model=DEFAULT_TTS_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=profile["voice_name"]
                    )
                )
            ),
        ),
    )

    audio_raw: bytes | None = None
    mime_type = "audio/L16;codec=pcm;rate=24000"
    for candidate in getattr(response, "candidates", None) or []:
        content = getattr(candidate, "content", None)
        for part in getattr(content, "parts", None) or []:
            inline_data = getattr(part, "inline_data", None)
            if inline_data and getattr(inline_data, "data", None):
                data_val = inline_data.data
                audio_raw = (
                    base64.b64decode(data_val)
                    if isinstance(data_val, str)
                    else data_val
                )
                mime_type = getattr(inline_data, "mime_type", None) or mime_type
                break
        if audio_raw:
            break

    if not audio_raw:
        raise RuntimeError("TTS model returned no audio bytes.")

    mime_lower = mime_type.lower()
    if any(fmt in mime_lower for fmt in ("wav", "mpeg", "mp3", "ogg")):
        result = (audio_raw, mime_type.split(";")[0].strip())
    else:
        rate = _extract_sample_rate(mime_type, default=24000)
        wav_bytes = pcm_to_wav(audio_raw, sample_rate=rate)
        result = (wav_bytes, "audio/wav")

    with _cache_lock:
        _audio_cache[cache_key] = result
        _audio_cache.move_to_end(cache_key)
        while len(_audio_cache) > _AUDIO_CACHE_MAX:
            _audio_cache.popitem(last=False)

    return result


def transcribe_speech(audio_bytes: bytes, mime_type: str = "audio/webm") -> str:
    """Transcribes spoken audio bytes into text using Gemini multimodal understanding."""
    if not audio_bytes:
        raise ValueError("Empty audio recording.")

    clean_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()
    if not clean_mime or clean_mime == "application/octet-stream":
        clean_mime = "audio/webm"

    client = genai.Client(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=3)
        )
    )
    response = client.models.generate_content(
        model=DEFAULT_STT_MODEL,
        contents=[
            types.Part.from_bytes(data=audio_bytes, mime_type=clean_mime),
            (
                "Transcribe the spoken words in this audio accurately in whatever language is spoken. "
                "Output ONLY the transcribed text with no commentary or quotes. "
                "If there is only silence or no intelligible speech, output an empty string."
            ),
        ],
    )
    return (getattr(response, "text", None) or "").strip()
