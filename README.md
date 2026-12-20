# caveman-agent

Simple ReAct agent
Agent generated with `agents-cli` version `0.1.2`

## Project Structure

```
caveman-agent/
├── app/         # Core agent code
│   ├── agent.py               # Main agent logic (Oracle & Tribe)
│   ├── council.py             # Council of Epochs (Parallel + Loop + Sequential ADK)
│   ├── tools.py               # Hardened tools, live search, gallery & cave wall lore
│   ├── multimodal.py          # Multimodal relic ingestion & Vision painting indexer
│   ├── dreams.py              # Autonomous Campfire Dreams & Mythic Era chapters
│   ├── omens_mcp_server.py    # Stdio MCP server (GitHub, TODOs, moon/sky, cave pulse)
│   ├── voice.py               # Voices Around the Campfire (Gemini TTS + WAV cache)
│   ├── rag_utils.py           # ChromaDB + Gemini embedding vector store
│   ├── web_server.py          # Living Cave Wall FastAPI + SSE server
│   ├── agent_runtime_app.py   # Agent Runtime application logic
│   └── app_utils/             # App utilities and helpers
├── frontend/                  # Living Cave Wall interactive web UI
├── cave_paintings/            # Generated Imagen 3 cave paintings & gallery manifest
├── tests/                     # Unit, integration, and load tests
├── GEMINI.md                  # AI-assisted development guide
└── pyproject.toml             # Project dependencies
```

> 💡 **Tip:** Use [Gemini CLI](https://github.com/google-gemini/gemini-cli) for AI-assisted development - project context is pre-configured in `GEMINI.md`.

## Requirements

Before you begin, ensure you have:

- **uv**: Python package manager (used for all dependency management in this project) - [Install](https://docs.astral.sh/uv/getting-started/installation/) ([add packages](https://docs.astral.sh/uv/concepts/dependencies/) with `uv add <package>`)
- **agents-cli**: Agents CLI - Install with `uv tool install google-agents-cli`
- **Google Cloud SDK**: For GCP services - [Install](https://cloud.google.com/sdk/docs/install)

## Quick Start

Install required packages:

```bash
agents-cli install
```

Test the agent with the **Living Cave Wall** interactive UI (includes **Oracle & Tribe** mode, **Council of Epochs** 3-era parallel debate, **Voices Around the Campfire** multi-persona Gemini TTS + mic voice input + procedural fire crackle, **True Multimodal Cave Memory** for images/diagrams/PDFs & visually indexed paintings, semantic ChromaDB Chronicle search, and inline Gemini Image Cave Gallery):

```bash
uv run python app/web_server.py
```

Then open http://127.0.0.1:8000 in your browser.

Or test the agent with the ADK local web server:

```bash
agents-cli playground
```

You can also use features from the [ADK](https://adk.dev/) CLI with `uv run adk`.

## Commands

| Command              | Description                                                                                 |
| -------------------- | ------------------------------------------------------------------------------------------- |
| `agents-cli install` | Install dependencies using uv                                                         |
| `agents-cli playground` | Launch local development environment                                                  |
| `agents-cli lint`    | Run code quality checks                                                               |
| `uv run pytest tests/unit tests/integration` | Run unit and integration tests                                                        |
| `agents-cli deploy`  | Deploy agent to Agent Runtime                                                                |
| `agents-cli publish gemini-enterprise` | Register deployed agent to Gemini Enterprise                    |

## 🛠️ Project Management

| Command | What It Does |
|---------|--------------|
| `agents-cli scaffold enhance` | Add CI/CD pipelines and Terraform infrastructure |
| `agents-cli infra cicd` | One-command setup of entire CI/CD pipeline + infrastructure |
| `agents-cli scaffold upgrade` | Auto-upgrade to latest version while preserving customizations |

---

## Development

Edit your agent logic in `app/agent.py` and test with `agents-cli playground` - it auto-reloads on save.

## Deployment

```bash
gcloud config set project <your-project-id>
agents-cli deploy
```

To add CI/CD and Terraform, run `agents-cli scaffold enhance`.
To set up your production infrastructure, run `agents-cli infra cicd`.

## Observability

Built-in telemetry exports to Cloud Trace, BigQuery, and Cloud Logging.

uv run python app/chat.py
uv run python app/test_rag.py
