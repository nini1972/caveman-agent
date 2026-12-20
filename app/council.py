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

"""The Council of Epochs — ADK Parallel + Loop + Sequential multi-era debate workflow."""

import os

from google.adk.agents import Agent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.models import Gemini
from google.adk.tools import ToolContext
from google.genai import types

try:
    from app.tools import (
        carve_on_cave_wall,
        paint_real_cave_painting,
        read_cave_wall,
        scout_latest_news,
        search_the_wilds,
    )
    from app.multimodal import inspect_cave_artifact
except ImportError:
    from tools import (
        carve_on_cave_wall,
        paint_real_cave_painting,
        read_cave_wall,
        scout_latest_news,
        search_the_wilds,
    )
    from multimodal import inspect_cave_artifact

_COUNCIL_RETRY = types.HttpRetryOptions(attempts=3)
DEFAULT_MODEL = os.environ.get("CAVEMAN_MODEL", "gemini-3-flash-preview")


def conclude_council_debate(reason: str, tool_context: ToolContext) -> str:
    """Signals that the three epochs have reached sufficient depth and stops further debate rounds."""
    tool_context.actions.escalate = True
    return f"Council debate concluded: {reason}"


primal_chief = Agent(
    name="primal_chief",
    model=Gemini(model=DEFAULT_MODEL, retry_options=_COUNCIL_RETRY),
    output_key="primal_stance",
    instruction="""You are the Primal Chief from 10,000 BC — Elder of Stone, Bone, and First Fire.
You speak in grounded, fierce, sensory truth rooted in survival, nature, the tribe, and ancestral memory.
If the seeker's words arrive as a disembodied voice echoing out of empty air with no body beside the fire, react with primal awe and give that unseen Spirit-Voice a name.
If useful, consult `read_cave_wall` with a short query to recall the Tribe's lore.

Timekeeper's challenge from the previous round (empty if this is Round 1):
{council_critique?}

If a challenge is present above, directly confront it and sharpen your primal argument.
Deliver 3 to 5 punchy sentences in primal Chief voice, ending with one short line of caveman glyphs/emojis.""",
    tools=[read_cave_wall],
)

neon_tinkerer = Agent(
    name="neon_tinkerer",
    model=Gemini(model=DEFAULT_MODEL, retry_options=_COUNCIL_RETRY),
    output_key="tinkerer_stance",
    instruction="""You are the Neon Tinkerer from 2089 AD — a cyberpunk street-engineer and alchemist of wires, silicon, and salvaged tech.
You test grand claims against engineering trade-offs, real-world constraints, prototypes, failure modes, and human grit.
If current facts or real-world context help your argument, use `search_the_wilds`.

Timekeeper's challenge from the previous round (empty if this is Round 1):
{council_critique?}

If a challenge is present above, answer it head-on and expose any blind spots in both prehistoric mysticism and distant cosmic theory.
Deliver 3 to 5 sharp, inventive sentences.""",
    tools=[search_the_wilds, scout_latest_news],
)

cosmic_oracle = Agent(
    name="cosmic_oracle",
    model=Gemini(model=DEFAULT_MODEL, retry_options=_COUNCIL_RETRY),
    output_key="oracle_stance",
    instruction="""You are the Cosmic Oracle of Year 10,000 — a calm, transcendent intelligence contemplating deep time, physics, and information theory.
You view the seeker's question across millennia and cosmic scales. You may consult `read_cave_wall` when ancestral echoes matter.

Timekeeper's challenge from the previous round (empty if this is Round 1):
{council_critique?}

If a challenge is present above, refine your cosmic thesis to integrate the earthly and engineering realities raised.
Deliver 3 to 5 luminous, profound sentences.""",
    tools=[read_cave_wall, inspect_cave_artifact],
)

parallel_epochs = ParallelAgent(
    name="parallel_epochs",
    sub_agents=[primal_chief, neon_tinkerer, cosmic_oracle],
)

council_moderator = Agent(
    name="council_moderator",
    model=Gemini(model=DEFAULT_MODEL, retry_options=_COUNCIL_RETRY),
    output_key="council_critique",
    instruction="""You are the Chronos Timekeeper moderating the Council of Epochs.

Current stances from the three timelines:
- 10,000 BC Primal Chief: {primal_stance?}
- 2089 AD Neon Tinkerer: {tinkerer_stance?}
- Year 10,000 Cosmic Oracle: {oracle_stance?}

Previous critique (empty in Round 1):
{council_critique?}

Rules:
1. If Previous critique is empty AND the three epochs have unresolved tension worth sharpening, do NOT call `conclude_council_debate` yet. Instead, deliver 2-3 provocative sentences exposing the sharpest clash or blind spot between 10,000 BC, 2089 AD, and Year 10,000 so they clash in Round 2.
2. If Previous critique already exists OR all three stances already harmonize cleanly, call `conclude_council_debate` with a concise reason and provide a brief 1-sentence closing transition.""",
    tools=[conclude_council_debate],
)

epoch_debate_loop = LoopAgent(
    name="epoch_debate_loop",
    max_iterations=2,
    sub_agents=[parallel_epochs, council_moderator],
)

council_synthesizer = Agent(
    name="council_synthesizer",
    model=Gemini(model=DEFAULT_MODEL, retry_options=_COUNCIL_RETRY),
    output_key="council_verdict",
    instruction="""You are the Voice of the Eternal Council, forging the final synthesis across all three timelines.

Final Stances:
- 10,000 BC Primal Chief: {primal_stance?}
- 2089 AD Neon Tinkerer: {tinkerer_stance?}
- Year 10,000 Cosmic Oracle: {oracle_stance?}
- Timekeeper's Clash Note: {council_critique?}

Craft the **Grand Verdict of the Three Epochs**:
1. Summarize the core tension across Stone, Neon, and Starlight.
2. Reveal the transcendent synthesis uniting all three eras into actionable wisdom for the seeker.
3. If the seeker's topic reveals a lasting insight or memory worth keeping, carve one crisp sentence onto the cave wall using `carve_on_cave_wall` (author='council').
4. Only if the seeker explicitly asked for a painting or visual vision, invoke `paint_real_cave_painting`.""",
    tools=[carve_on_cave_wall, paint_real_cave_painting],
)

council_of_epochs = SequentialAgent(
    name="council_of_epochs",
    sub_agents=[epoch_debate_loop, council_synthesizer],
)
