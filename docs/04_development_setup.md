# 04 - Development setup and repository layout

## Recommended machine/environment

A modern Windows laptop with WSL2/Ubuntu or a native Ubuntu installation is fine. For an approximately 16 GB RAM, CPU-focused machine, start with text fixtures and lightweight inference; do not assume large Whisper or LLM models will be responsive locally.

**Install (before development):**

- Git and a GitHub account for source control.
- Python 3.12+ and a project environment tool (`uv` recommended; `venv` + `pip` also works).
- Node.js current LTS and npm/pnpm.
- VS Code, Antigravity, Claude Code, or another coding assistant.
- SQLite (built into Python) and optionally a database browser.
- Docker Desktop/Engine only when container packaging becomes useful.
- Optional Ollama for local inference; do not require it for tests or fixture demo.

Version availability and exact install commands can change; consult upstream documentation before installing.

## Stack selection

| Layer | v0.1 choice | Why |
| --- | --- | --- |
| Backend | FastAPI + Pydantic | Familiar Python, validated APIs, automatic schema |
| Domain | Pure Python services | Testable business rules without LLM calls |
| Persistence | SQLite + SQLAlchemy + Alembic | Local, portable, versioned schema |
| Search | SQLite FTS5 | Cheap transcript retrieval, no vector service |
| Frontend | React + TypeScript + Vite | Familiar portfolio stack, fast dev loop |
| Testing | pytest + HTTP API tests, Vitest/Playwright later | Reliability and regression |
| Lint/types | Ruff + mypy/pyright; TypeScript strict | Catch defects before manual testing |
| AI orchestration | Plain Python, LangGraph when needed | Avoid premature complexity |
| Models | Fixture stub, optional Ollama/BYOK | Zero-key starting point |
| Audio (later) | faster-whisper | Optional CPU transcription with timestamps |
| Integrations (later) | GitHub REST API | Real read/write workflows with approval |

## Proposed repository layout

```text
meetflow/
  AGENTS.md
  README.md
  docs/
  apps/web/
    src/components/
    src/pages/
    src/api/
    src/types/
    package.json
  services/
    api/
      app/main.py
      app/routes/
      app/schemas/
      pyproject.toml
    domain/
      people.py
      commitments.py
      events.py
      decisions.py
      provenance.py
    ingestion/
      transcript_parser.py
      import_service.py
    ai/
      providers/
      extraction.py
      matching.py
      grounded_qa.py
  data/fixtures/
    project_alpha/
  tests/
    unit/
    integration/
    evaluation/
  scripts/
  .github/workflows/
  .env.example
```

This is a target design, **not** an existing implemented directory tree. Keep `domain` importable without `api` or `ai` dependencies.

## Local workflow once the first sprint is scaffolded

```bash
# Commands below are expected conventions, not verified until source exists.
git clone <your-future-repo-url>
cd meetflow

# Python (depending on scaffold chosen)
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q

# Frontend (after it exists)
cd apps/web
npm install
npm run dev
```

Windows PowerShell uses `.venv\Scripts\Activate.ps1` instead of `source`. Prefer an integrated `Makefile`/scripts later with `make dev` or `./scripts/dev.sh` on Linux.

Proposed local URLs after implementation: frontend `http://localhost:5173`, backend `http://localhost:8000`, docs `http://localhost:8000/docs`.

## Model configuration, later

`.env.example` should **not** contain secrets:

```dotenv
MEETFLOW_DATABASE_URL=sqlite:///./data/meetflow.db
MEETFLOW_MODEL_PROVIDER=fixture
MEETFLOW_ALLOW_REMOTE_INFERENCE=false
MEETFLOW_MODEL_MAX_CALLS_PER_JOB=5
MEETFLOW_MODEL_MAX_OUTPUT_TOKENS=1200
# Optional future keys entered locally, never committed:
# MEETFLOW_LLM_API_KEY=
```

No model call should be made unless the user explicitly chooses a provider. Mock/fixture mode should remain fully functional even without Ollama.

## Development quality gates

- `pytest -q` for domain/parsers and API integration.
- Ruff/check formatting and type checking once configured.
- Frontend build and strict TypeScript check.
- Manual click-through of source references: event card -> raw transcript segment.
- Verify repeated import doesn't multiply events.
- Verify no network request to any LLM service in fixture mode.

## When to add Docker or desktop packaging

Start with a simple "clone, install, run locally" web app. Add Docker Compose when packaging reduces friction and the app works. An actual desktop installer (e.g. Tauri) is a later distribution decision, not a sprint-one dependency.
