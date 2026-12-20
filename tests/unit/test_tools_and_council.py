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

"""Unit and API endpoint tests for cleaned tools, Council of Epochs, and Living Cave Wall."""

import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
from google.adk.agents import LoopAgent, ParallelAgent, SequentialAgent

from app import agent as agent_module
from app import tools as tools_module
from app.council import council_of_epochs
from app.web_server import web_app


def test_count_with_stones_valid_and_guards() -> None:
    assert "42" in tools_module.count_with_stones("6 * 7")
    assert "3.5" in tools_module.count_with_stones("7 / 2")
    assert "3" in tools_module.count_with_stones("7 // 2")
    assert "1" in tools_module.count_with_stones("7 % 2")
    assert "-5" in tools_module.count_with_stones("-5")

    # Booleans and oversized exponents must be rejected
    bool_res = tools_module.count_with_stones("True + 1")
    assert "confused" in bool_res.lower()

    pow_res = tools_module.count_with_stones("2 ** 10000")
    assert "confused" in pow_res.lower() or "too large" in pow_res.lower()

    syntax_res = tools_module.count_with_stones("__import__('os').system('echo hi')")
    assert "confused" in syntax_res.lower()


def test_weave_runes_of_logic_safe_and_blocked() -> None:
    ok = tools_module.weave_runes_of_logic("import math\nprint(math.factorial(6))")
    assert "720" in ok

    for unsafe_code in [
        "import os\nprint(os.getcwd())",
        "import subprocess\nprint('hi')",
        "print(open('secret.txt').read())",
        "print(eval('1+1'))",
    ]:
        res = tools_module.weave_runes_of_logic(unsafe_code)
        assert "warded off unsafe runes" in res.lower()


def test_summarize_ancient_lore_archives_and_compacts(tmp_path, monkeypatch) -> None:
    wall_file = tmp_path / "cave_wall.json"
    archive_file = tmp_path / "cave_wall_archive.json"

    initial_entries = [
        {"timestamp": "2026-05-01T00:00:00", "fact": "GREAT SUMMARY of ancient lore: Old era.", "type": "summary"},
        {"timestamp": "2026-05-02T00:01:00", "fact": "Fire warms tribe.", "type": "lore"},
        {"timestamp": "2026-05-02T00:02:00", "fact": "Scout saw stars.", "type": "lore"},
        {"timestamp": "2026-05-02T00:03:00", "fact": "Painter drew mammoth.", "type": "lore"},
        {"timestamp": "2026-05-02T00:04:00", "fact": "Oracle counted spiral.", "type": "lore"},
        {"timestamp": "2026-05-02T00:05:00", "fact": "Echo-of-Tomorrow returned.", "type": "lore"},
    ]
    wall_file.write_text(json.dumps(initial_entries), encoding="utf-8")

    monkeypatch.setattr(tools_module, "CAVE_WALL_FILE", str(wall_file))
    monkeypatch.setattr(agent_module, "CAVE_WALL_FILE", str(wall_file))
    monkeypatch.setattr(agent_module, "CAVE_WALL_ARCHIVE_FILE", str(archive_file))

    indexed = []
    monkeypatch.setattr(agent_module, "add_to_vector_store", lambda text, meta=None: indexed.append((text, meta)))

    class FakeSessionService:
        def create_session_sync(self, **_kwargs):
            return SimpleNamespace(id="fake_session")

    class FakeRunner:
        def __init__(self, **_kwargs):
            pass

        def run(self, **_kwargs):
            yield SimpleNamespace(
                content=SimpleNamespace(
                    parts=[SimpleNamespace(text="UG. FIRE. STARS. MAMMOTH. ECHO.")]
                )
            )

    monkeypatch.setattr("google.adk.sessions.InMemorySessionService", FakeSessionService)
    monkeypatch.setattr("google.adk.runners.Runner", FakeRunner)

    result = agent_module.summarize_ancient_lore()
    assert "5 ancient carvings were archived" in result

    compacted_wall = json.loads(wall_file.read_text(encoding="utf-8"))
    assert len(compacted_wall) == 2
    assert compacted_wall[-1]["type"] == "summary"
    assert compacted_wall[-1]["compacted_count"] == 5
    assert "UG. FIRE. STARS. MAMMOTH. ECHO." in compacted_wall[-1]["fact"]

    archived_batches = json.loads(archive_file.read_text(encoding="utf-8"))
    assert len(archived_batches) == 1
    assert len(archived_batches[0]["entries"]) == 5
    assert len(indexed) == 1


def test_council_of_epochs_structure() -> None:
    assert isinstance(council_of_epochs, SequentialAgent)
    assert len(council_of_epochs.sub_agents) == 2

    debate_loop, synthesizer = council_of_epochs.sub_agents
    assert isinstance(debate_loop, LoopAgent)
    assert debate_loop.max_iterations == 2
    assert synthesizer.name == "council_synthesizer"

    assert len(debate_loop.sub_agents) == 2
    parallel_stage, moderator = debate_loop.sub_agents
    assert isinstance(parallel_stage, ParallelAgent)
    assert moderator.name == "council_moderator"

    epoch_names = [a.name for a in parallel_stage.sub_agents]
    assert epoch_names == ["primal_chief", "neon_tinkerer", "cosmic_oracle"]

    # Ensure distinct agent instances (no parent collision with oracle's direct sub-agents)
    assert len({id(a) for a in parallel_stage.sub_agents}) == 3


def test_web_server_endpoints() -> None:
    client = TestClient(web_app)

    home = client.get("/")
    assert home.status_code == 200
    assert "THE LIVING CAVE WALL" in home.text

    status = client.get("/api/status")
    assert status.status_code == 200
    status_json = status.json()
    assert status_json["status"] == "awake"
    assert status_json["modes"] == ["oracle", "council"]
    assert status_json["lore_count"] >= 1
    assert status_json["painting_count"] >= 2
    assert len(status_json["agents"]) >= 8

    lore = client.get("/api/lore")
    assert lore.status_code == 200
    lore_json = lore.json()
    assert lore_json["mode"] == "chronicle"
    assert len(lore_json["entries"]) >= 1

    paintings = client.get("/api/paintings")
    assert paintings.status_code == 200
    painting_list = paintings.json()["paintings"]
    assert len(painting_list) >= 2

    first_url = painting_list[0]["url"]
    img_res = client.get(first_url)
    assert img_res.status_code == 200
    assert img_res.headers["content-type"].startswith("image/")


def test_paint_real_cave_painting_gemini_image(tmp_path, monkeypatch) -> None:
    paintings_dir = tmp_path / "cave_paintings"
    manifest_file = paintings_dir / "gallery.json"

    monkeypatch.setattr(tools_module, "PAINTINGS_DIR", str(paintings_dir))
    monkeypatch.setattr(tools_module, "GALLERY_MANIFEST_FILE", str(manifest_file))

    indexed = []
    monkeypatch.setattr(
        tools_module,
        "add_to_vector_store",
        lambda text, meta=None: indexed.append((text, meta)),
    )

    fake_bytes = b"\x89PNG\r\n\x1a\nfakedata"

    class FakeModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                candidates=[
                    SimpleNamespace(
                        content=SimpleNamespace(
                            parts=[
                                SimpleNamespace(
                                    inline_data=SimpleNamespace(
                                        mime_type="image/png",
                                        data=fake_bytes,
                                    )
                                )
                            ]
                        )
                    )
                ]
            )

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)

    result = tools_module.paint_real_cave_painting("glowing star canoe")
    assert "/paintings/painting_" in result
    assert ".png" in result

    saved_files = list(paintings_dir.glob("painting_*.png"))
    assert len(saved_files) == 1
    assert saved_files[0].read_bytes() == fake_bytes

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert len(manifest) == 1
    assert manifest[0]["prompt"] == "glowing star canoe"
    assert manifest[0]["model"] == tools_module.DEFAULT_IMAGE_MODEL
    assert len(indexed) == 1


def test_clean_text_for_speech_and_pcm_to_wav() -> None:
    from app.voice import clean_text_for_speech, pcm_to_wav

    raw = "## Heading 🔥\nCheck `math.pi` at https://example.com!\n```python\nprint(1)\n```\n**Bold truth.**"
    cleaned = clean_text_for_speech(raw)
    assert "https://" not in cleaned
    assert "```" not in cleaned
    assert "the runes of logic" in cleaned
    assert "Bold truth." in cleaned

    wav_bytes = pcm_to_wav(b"\x00\x01" * 1200, sample_rate=24000)
    assert wav_bytes[:4] == b"RIFF"
    assert wav_bytes[8:12] == b"WAVE"


def test_voice_endpoints_and_caching(monkeypatch) -> None:
    from app import voice as voice_module

    voice_module._audio_cache.clear()
    call_count = 0

    class FakeModels:
        def generate_content(self, **_kwargs):
            nonlocal call_count
            call_count += 1
            return SimpleNamespace(
                candidates=[
                    SimpleNamespace(
                        content=SimpleNamespace(
                            parts=[
                                SimpleNamespace(
                                    inline_data=SimpleNamespace(
                                        mime_type="audio/L16;codec=pcm;rate=24000",
                                        data=b"\x01\x00" * 600,
                                    )
                                )
                            ]
                        )
                    )
                ]
            )

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)

    client = TestClient(web_app)
    profiles_res = client.get("/api/voice/profiles")
    assert profiles_res.status_code == 200
    assert "tribe_chief" in profiles_res.json()["profiles"]

    r1 = client.post("/api/voice/speak", json={"text": "Ug! Fire warm!", "speaker": "tribe_chief"})
    assert r1.status_code == 200
    assert r1.headers["content-type"].startswith("audio/wav")
    assert r1.content[:4] == b"RIFF"
    assert call_count == 1

    # Second identical call should hit the in-memory LRU cache
    r2 = client.post("/api/voice/speak", json={"text": "Ug! Fire warm!", "speaker": "tribe_chief"})
    assert r2.status_code == 200
    assert call_count == 1


def test_voice_transcribe_endpoint(monkeypatch) -> None:
    class FakeModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(text="Hello Chief Grog, can you hear me?")

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)

    client = TestClient(web_app)
    bad = client.post("/api/voice/transcribe", content=b"tiny", headers={"Content-Type": "audio/webm"})
    assert bad.status_code == 400

    ok = client.post(
        "/api/voice/transcribe",
        content=b"\x00" * 512,
        headers={"Content-Type": "audio/webm;codecs=opus"},
    )
    assert ok.status_code == 200
    assert ok.json() == {"text": "Hello Chief Grog, can you hear me?"}


def test_multimodal_relic_upload_and_list(tmp_path, monkeypatch) -> None:
    from app import multimodal as mm_module
    from app import web_server as ws_module

    relics_dir = tmp_path / "cave_relics"
    manifest_file = relics_dir / "relics.json"
    wall_file = tmp_path / "cave_wall.json"
    wall_file.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(mm_module, "RELICS_DIR", str(relics_dir))
    monkeypatch.setattr(mm_module, "RELICS_MANIFEST_FILE", str(manifest_file))
    monkeypatch.setattr(mm_module, "CAVE_WALL_FILE", str(wall_file))
    monkeypatch.setattr(tools_module, "CAVE_WALL_FILE", str(wall_file))
    monkeypatch.setattr(mm_module, "load_cave_wall_entries", lambda: json.loads(wall_file.read_text(encoding="utf-8")))

    indexed = []
    monkeypatch.setattr(mm_module, "add_to_vector_store", lambda text, meta=None: indexed.append((text, meta)))

    class FakeModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                text=json.dumps({
                    "title": "Glowing Star Map",
                    "visual_summary": "A circular star diagram showing Andromeda.",
                    "caveman_impression": "Ug! Shiny sky dots show path home.",
                    "tags": "stars, map, andromeda",
                })
            )

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)
    monkeypatch.setattr(ws_module, "get_vector_store_count", lambda: 1)

    client = TestClient(web_app)
    res = client.post(
        "/api/relics/upload",
        content=b"\x89PNG\r\n\x1a\n" + b"\x00" * 64,
        headers={"Content-Type": "image/png", "X-Filename": "star_map.png"},
    )
    assert res.status_code == 200
    relic = res.json()["relic"]
    assert relic["title"] == "Glowing Star Map"
    assert relic["kind"] == "image"
    assert relic["url"].startswith("/relics/relic_")
    assert len(indexed) == 1

    saved = relics_dir / relic["filename"]
    assert saved.exists()
    assert len(mm_module.list_relics()) == 1

    wall = json.loads(wall_file.read_text(encoding="utf-8"))
    assert len(wall) == 1 and wall[0]["type"] == "relic"


def test_index_existing_paintings(tmp_path, monkeypatch) -> None:
    from app import multimodal as mm_module

    paintings_dir = tmp_path / "cave_paintings"
    paintings_dir.mkdir()
    img = paintings_dir / "painting_20260502_181853.jpg"
    img.write_bytes(b"\xff\xd8\xff\xe0fakejpg")
    manifest_file = paintings_dir / "gallery.json"

    monkeypatch.setattr(mm_module, "PAINTINGS_DIR", str(paintings_dir))
    monkeypatch.setattr(tools_module, "PAINTINGS_DIR", str(paintings_dir))
    monkeypatch.setattr(tools_module, "GALLERY_MANIFEST_FILE", str(manifest_file))

    indexed = []
    monkeypatch.setattr(mm_module, "add_to_vector_store", lambda text, meta=None: indexed.append((text, meta)))

    class FakeModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                text=json.dumps({
                    "title": "Flaming Sky Canoe",
                    "visual_summary": "Red ochre figure beside a flaming sky vessel.",
                    "caveman_impression": "Ug! Boat fly on fire!",
                    "tags": "boat, fire, ochre",
                })
            )

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)

    first = mm_module.index_existing_paintings()
    assert first["indexed_count"] == 1
    assert first["skipped_count"] == 0
    assert first["paintings"][0]["visual_indexed"] is True
    assert first["paintings"][0]["title"] == "Flaming Sky Canoe"
    assert len(indexed) == 1

    # Second run skips already-indexed paintings
    second = mm_module.index_existing_paintings()
    assert second["indexed_count"] == 0
    assert second["skipped_count"] == 1
    assert len(indexed) == 1


def test_dream_cycle_and_mark_seen(tmp_path, monkeypatch) -> None:
    from app import dreams as dreams_module

    eras_file = tmp_path / "mythic_eras.json"
    wall_file = tmp_path / "cave_wall.json"
    wall_file.write_text(
        json.dumps([
            {"timestamp": "2026-12-19T22:00:00", "fact": "Finite machines meet infinite Phi.", "type": "lore"},
            {"timestamp": "2026-12-19T22:47:56", "fact": "Sacred matka purified by sun and fire.", "type": "lore"},
        ]),
        encoding="utf-8",
    )

    monkeypatch.setattr(dreams_module, "MYTHIC_ERAS_FILE", str(eras_file))
    monkeypatch.setattr(dreams_module, "CAVE_WALL_FILE", str(wall_file))
    monkeypatch.setattr(dreams_module, "load_cave_wall_entries", lambda: json.loads(wall_file.read_text(encoding="utf-8")))
    monkeypatch.setattr(dreams_module, "list_relics", lambda: [])
    monkeypatch.setattr(dreams_module, "list_cave_paintings", lambda: [])
    monkeypatch.setattr(dreams_module, "search_vector_store", lambda _q, k=6: [])

    indexed = []
    monkeypatch.setattr(dreams_module, "add_to_vector_store", lambda text, meta=None: indexed.append((text, meta)))
    monkeypatch.setattr(
        dreams_module,
        "paint_real_cave_painting",
        lambda _p: "Painted! View at /paintings/painting_20261220_003500.png",
    )

    class FakeModels:
        def generate_content(self, contents, config=None, **_kwargs):
            if config is not None:
                return SimpleNamespace(
                    text=json.dumps({
                        "era_title": "The Song of the Finite Stone",
                        "epoch_summary": "The Tribe dreamed of Phi spirals and sacred earthen vessels.",
                        "key_symbols": ["Phi Spiral", "Sacred Matka", "First Fire"],
                        "prophecy": "When the finite stone listens, the infinite answers.",
                        "painting_prompt": "Sacred clay vessel beside a glowing Phi spiral on cave stone.",
                    })
                )
            return SimpleNamespace(text="A fierce dream echo around the quiet fire.")

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)

    dream = dreams_module.run_dream_cycle(paint=True)
    assert dream["chapter_number"] == 1
    assert dream["roman"] == "I"
    assert dream["era_title"] == "The Song of the Finite Stone"
    assert dream["painting_url"] == "/paintings/painting_20261220_003500.png"
    assert dream["seen"] is False
    assert len(indexed) == 1

    saved = dreams_module.list_dreams()
    assert len(saved) == 1
    assert dreams_module.mark_dreams_seen(dream["id"]) == 1
    assert dreams_module.list_dreams()[0]["seen"] is True


def test_weave_runes_of_logic_generates_chart(tmp_path, monkeypatch) -> None:
    charts_dir = tmp_path / "cave_charts"
    monkeypatch.setattr(tools_module, "CHARTS_DIR", str(charts_dir))
    indexed = []
    monkeypatch.setattr(tools_module, "add_to_vector_store", lambda text, meta=None: indexed.append((text, meta)))

    plot_code = (
        "import matplotlib.pyplot as plt\n"
        "xs = [1, 2, 3, 4, 5]\n"
        "ys = [1, 1, 2, 3, 5]\n"
        "plt.plot(xs, ys, color='#f59e0b', marker='o')\n"
        "plt.title('Fibonacci Spark')\n"
        "print('max=', max(ys))\n"
    )
    res = tools_module.weave_runes_of_logic(plot_code)
    assert "max= 5" in res
    assert "/charts/chart_" in res
    saved = list(charts_dir.glob("chart_*.png"))
    assert len(saved) == 1
    assert saved[0].read_bytes()[:4] == b"\x89PNG"
    assert len(indexed) == 1

    # Ensure unsafe imports remain blocked
    blocked = tools_module.weave_runes_of_logic("import matplotlib.pyplot as plt\nimport os\nprint(os.getcwd())")
    assert "warded off unsafe runes" in blocked.lower()


def test_repaint_chart_as_cave_painting(tmp_path, monkeypatch) -> None:
    charts_dir = tmp_path / "cave_charts"
    paintings_dir = tmp_path / "cave_paintings"
    charts_dir.mkdir()
    chart_file = charts_dir / "chart_20261220_150000.png"
    chart_file.write_bytes(b"\x89PNG\r\n\x1a\nfakechart")
    manifest_file = paintings_dir / "gallery.json"

    monkeypatch.setattr(tools_module, "CHARTS_DIR", str(charts_dir))
    monkeypatch.setattr(tools_module, "PAINTINGS_DIR", str(paintings_dir))
    monkeypatch.setattr(tools_module, "GALLERY_MANIFEST_FILE", str(manifest_file))
    indexed = []
    monkeypatch.setattr(tools_module, "add_to_vector_store", lambda text, meta=None: indexed.append((text, meta)))

    fake_img = b"\x89PNG\r\n\x1a\nrepaintedochre"

    class FakeModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                candidates=[
                    SimpleNamespace(
                        content=SimpleNamespace(
                            parts=[
                                SimpleNamespace(
                                    inline_data=SimpleNamespace(
                                        mime_type="image/png",
                                        data=fake_img,
                                    )
                                )
                            ]
                        )
                    )
                ]
            )

    class FakeClient:
        def __init__(self, **_kwargs):
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)

    result = tools_module.repaint_chart_as_cave_painting("latest", "Fibonacci growth")
    assert "/paintings/painting_" in result
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert len(manifest) == 1
    assert manifest[0]["source_chart"] == "chart_20261220_150000.png"
    assert len(indexed) == 1


def test_omens_mcp_server_and_endpoint() -> None:
    from google.adk.tools.mcp_tool import McpToolset
    from app import omens_mcp_server as omens_mod

    sky = omens_mod.read_daily_sky_and_time()
    assert "moon_phase" in sky and "part_of_day" in sky and "season" in sky

    ws = omens_mod.read_workspace_omens()
    assert isinstance(ws["open_todos"], list)
    assert isinstance(ws["recent_workspace_items"], list)

    pulse = omens_mod.read_cave_chronicle_pulse()
    assert pulse["total_lore"] >= 1

    assert agent_module.omen_seer.name == "omen_seer"
    assert any(isinstance(t, McpToolset) for t in agent_module.omen_seer.tools)

    client = TestClient(web_app)
    omens_res = client.get("/api/omens")
    assert omens_res.status_code == 200
    body = omens_res.json()
    assert set(body.keys()) >= {"sky", "github", "workspace", "cave"}

    charts_res = client.get("/api/charts")
    assert charts_res.status_code == 200
    assert "charts" in charts_res.json()
