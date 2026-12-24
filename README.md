# MeetFlow - The Memory of Your Team's Decisions

**Status:** Milestones 1-6 are complete; Milestone 7 local release baseline is complete, with cross-platform verification still outstanding.
**Planning baseline:** 11 December 2026.  
**Goal:** build a local-first, open-source, agentic application that tracks how commitments, decisions, dependencies, and explanations evolve across meetings.

## Product in one sentence

MeetFlow transforms a series of meeting transcripts into **evidence-backed, versioned project memory**: who committed to what, what changed later, and what the meetings actually establish about why it changed.

## North-star demonstration

Load four **synthetic** sprint meeting transcripts. Open the "API pagination" timeline and inspect:

1. Anna promises to finish pagination by December 4.
2. Andreu flags an authentication dependency in a subsequent meeting.
3. Anna explicitly moves her target to December 10 and cites the blocked authentication work.
4. Authentication becomes available, but the pagination commitment is still due December 10.

Ask: **"Why was the API release delayed?"** MeetFlow traces the relevant statements, distinguishes explicitly stated reasons from speculation, and links every claim to a specific meeting and transcript segment.

Other supported questions:

- "What did Anna originally promise?"
- "Which decisions have been reversed this month?"
- "What changed between meetings two and four?"
- "What commitments does Andreu currently own?"

## Decisions made for the initial version

1. **Memory first, transcription later.** Import text/Markdown transcripts with known speakers and dates before adding audio processing or speaker diarization.
2. **Evidence is mandatory.** A purported commitment, change, reason, or Q&A claim must point to an existing source segment. Missing evidence yields "unknown" or "not established."
3. **Versioned records, not overwritten task summaries.** Keep an append-only history of accepted changes; current status is a derived view.
4. **Humans confirm ambiguous changes.** AI may propose entity matches, owners, or causal links; a review queue resolves uncertain proposals.
5. **Local-first and low-cost.** Python/FastAPI, SQLite/FTS5, React/TypeScript. The fixture-backed demo works without any model API key.
6. **Optional LLMs.** A model-provider interface permits local inference or bring-your-own API key; never tie data to one vendor.
7. **No unattended external writes.** Integrations such as GitHub issue creation are deferred and must require review, destination selection, and explicit confirmation.
8. **Built using coding agents, not by accepting unverified generated code.** Small implementation increments with tests and manual inspection.

## Read in this order

| File | Why it matters |
| --- | --- |
| [01 - Product and scope](docs/01_product_and_scope.md) | Users, outcomes, differentiator, acceptance criteria |
| [02 - Data model and provenance](docs/02_information_model_and_provenance.md) | People, evidence, commitments, versions, contradictions, explanations |
| [03 - Architecture and AI pipeline](docs/03_architecture_and_agent_design.md) | APIs, storage, orchestration, grounding, approval boundaries |
| [04 - Development setup](docs/04_development_setup.md) | Local environment, stack, proposed repository structure |
| [05 - Coding-agent workflow](docs/05_ai_coding_agent_workflow.md) | Antigravity/Claude workflow and guardrails |
| [06 - Roadmap](docs/06_roadmap_and_milestones.md) | Vertical slices and feature gates |
| [07 - Budget and distribution](docs/07_budget_and_distribution.md) | Run costs, model options, installability |
| [08 - Evaluation, risk, and ethics](docs/08_evaluation_risks_and_ethics.md) | Gold dataset, measurable agent quality, privacy |
| [09 - First sprint and decisions](docs/09_first_sprint_and_decision_log.md) | Concrete tasks and copy/paste coding-agent prompt |
| [10 - Sources](docs/10_references.md) | Verified framework and policy references |
| [11 - Demo scenario and gold answers](docs/11_demo_scenario_and_gold_answers.md) | A usable four-meeting synthetic test case |
| [12 - API and UX contract](docs/12_api_and_ui_contract.md) | Screen flows, initial REST contracts, interaction states |
| [AGENTS.md](AGENTS.md) | Rules for AI coding assistants editing the repository |

## Product boundaries

**MeetFlow is not** a surveillance tool, employee productivity scorer, autonomous judge of blame, or a mechanism for predicting human motives. It tracks **documented statements and reviewed interpretations**, not objective truth about what happened outside the recorded discussion.

**Source data:** the first demo uses fabricated names and synthetic transcripts. Do not upload workplace recordings, private meeting content, or employer information to personal cloud-model accounts without authorization and appropriate data-protection safeguards.

## Future repo structure (not yet implemented)

```text
meetflow/
  README.md
  AGENTS.md
  docs/
  apps/web/                    # React, TypeScript, Vite
  services/api/                # FastAPI HTTP application
  services/domain/             # commitments, events, evidence, identity
  services/ingestion/          # transcript parsers and import pipeline
  services/ai/                 # provider adapters, extraction, linking, Q&A
  services/integrations/       # optional approved external actions
  data/fixtures/              # fabricated meetings and gold labels
  tests/                      # domain, API, retrieval, model-eval tests
  scripts/
  .github/workflows/
```

## Portfolio thesis

> I built a local-first agentic meeting-intelligence product that transforms transcripts into a versioned, evidence-linked record of project commitments and decisions. It resolves cross-meeting changes, answers historical questions with traceable sources, and gates ambiguous or external actions behind human review. I evaluated extraction, entity resolution, change attribution, and citation grounding against synthetic gold-standard meeting histories.

Only claim features from this statement after implementing and verifying them.

## Local setup

The current app is an offline FastAPI and React demo. It imports four synthetic text meetings into a local SQLite database, exposes
source segments, and replays six accepted events into an evidence-linked
pagination timeline. The current due date is December 10; the original
December 4 deadline remains preserved. It also provides deterministic extraction
proposals with evidence links and a review queue. An opt-in structured-output
adapter can wrap a local or BYOK model transport; no model endpoint is called by
default. Accepted proposals can become evidence-linked internal project actions;
external integrations remain deferred.

### Quick start

After installing the backend and frontend dependencies once, start both local
services from the repository root:

```bash
./scripts/start_local.sh
```

Open `http://127.0.0.1:5173`. The API runs at
`http://127.0.0.1:8000`, applies Alembic migrations before starting, and seeds
the synthetic Project Alpha workspace idempotently.

To remove the default local database and recordings and recreate the demo:

```bash
./scripts/reset_demo.sh --yes
./scripts/start_local.sh
```

The default local data paths are `services/api/data/meetflow.db` and
`services/api/data/recordings/`. Override them with `MEETFLOW_DATABASE_PATH`
and `MEETFLOW_RECORDINGS_DIR` when needed. The reset script requires
`--yes` and only targets those configured local paths.

### Optional local Ollama chat

Fixture mode is the default and does not contact a model service. To use a
locally running Ollama model for Ask MeetFlow, start Ollama and set:

```bash
export MEETFLOW_MODEL_PROVIDER=ollama
export MEETFLOW_OLLAMA_URL=http://127.0.0.1:11434
export MEETFLOW_OLLAMA_MODEL=llama3.2:latest  # optional; first installed model is used otherwise
./scripts/start_local.sh
```

MeetFlow discovers models through Ollama's local `/api/tags` endpoint and sends
only a bounded set of workspace transcript segments to the selected model.
Returned citations are validated against those segments. If Ollama is selected
but unavailable, the API returns an explicit error; it never silently falls
back to fixture mode.

### Optional Gemini chat

Gemini is an explicit remote provider and remains disabled unless remote
inference is enabled. Keep the key in the ignored root `.env` file; never put it
in frontend code or commit it:

```bash
GOOGLE_API_KEY=your-google-ai-studio-key
MEETFLOW_MODEL_PROVIDER=gemini
MEETFLOW_GEMINI_MODEL=gemini-3.5-flash-lite
MEETFLOW_GEMINI_TRANSCRIPTION_MODEL=gemini-transcribe-1
MEETFLOW_ALLOW_REMOTE_INFERENCE=true
```

The API key is used only by the backend. Gemini receives the same bounded,
workspace-scoped evidence bundle as Ollama, and generated citations are
validated before the answer is returned. Fixture mode remains the default and
no provider fallback occurs when Gemini is unavailable.

The recording panel also offers `Gemini cloud` for speech-to-text. It sends the
authorized audio file to the configured Gemini transcription model and stores
timestamped transcript segments locally. Existing transcripts are idempotent;
delete an earlier Fixture transcript before testing a different provider.

### Release verification

Run the complete local release checks from the repository root:

```bash
./scripts/verify_release.sh
```

This verifies shell scripts, a fresh migration, backend tests/lint, and the
frontend production build. CI runs the same checks on pushes and pull requests.

### Backend

```bash
cd services/api
uv venv .venv
uv pip install --python .venv/bin/python -e '.[dev]'
MEETFLOW_DATABASE_URL=sqlite:///./data/meetflow.db .venv/bin/alembic upgrade head
pytest -q
ruff check .
.venv/bin/uvicorn app.main:app --reload --port 8000
```

The API is available at `http://localhost:8000`, with the demo response at
`http://localhost:8000/api/v1/demo/meeting`. Persistent transcript routes are:

```text
GET  /health
POST /api/v1/workspaces/{workspace_id}/meetings
GET  /api/v1/workspaces/{workspace_id}/meetings
GET  /api/v1/workspaces/{workspace_id}/overview
GET  /api/v1/meetings/{meeting_id}/segments
GET  /api/v1/commitments/{commitment_id}/timeline
POST /api/v1/workspaces/{workspace_id}/questions
GET  /api/v1/workspaces/{workspace_id}/search/segments?q=...
GET  /api/v1/workspaces/{workspace_id}/evidence/{segment_id}
POST /api/v1/workspaces/{workspace_id}/recordings
POST /api/v1/workspaces/{workspace_id}/recordings/{recording_id}/transcribe
GET  /api/v1/workspaces/{workspace_id}/recordings/{recording_id}/audio
GET  /api/v1/workspaces/{workspace_id}/recordings/{recording_id}/transcript
POST /api/v1/workspaces/{workspace_id}/recordings/{recording_id}/transcript/corrections
GET  /api/v1/workspaces/{workspace_id}/proposals
POST /api/v1/workspaces/{workspace_id}/proposals/{proposal_id}/review
GET  /api/v1/workspaces/{workspace_id}/people/{person_id}/timeline
GET  /api/v1/workspaces/{workspace_id}/topics/{topic_id}/timeline
GET  /api/v1/workspaces/{workspace_id}/actions
GET  /api/v1/workspaces/{workspace_id}/actions/{action_id}
PATCH /api/v1/workspaces/{workspace_id}/actions/{action_id}
POST /api/v1/workspaces/{workspace_id}/actions/{action_id}/status
GET  /api/v1/workspaces/{workspace_id}/actions/{action_id}/history
```

The app also ensures the current schema exists when it starts; the Alembic
command above records the explicit migration state for a database.

The default demo seeds all four Project Alpha meetings and an idempotent
six-event history: original promise, dependency report, progress report,
explicit deadline revision, dependency clearance and deadline reaffirmation.
The frontend lists the four imported meetings and resolves evidence links
from every timeline meeting, not just M1. The Ask MeetFlow form supports “What did Anna originally promise?” and abstains with
`insufficient_evidence` for unsupported questions. The review queue displays
deterministic proposals and their evidence, and supports accept, reject, and
correction actions with an audit trail.

### Frontend

In another terminal:

```bash
cd apps/web
npm install
npm run typecheck
npm run build
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to the local
backend. No model API key or network inference is required.
