# 09 - First sprint and architectural decision log

## First sprint objective

Create a **small visible, deterministic vertical slice** that imports two synthetic text meetings, stores evidence segments, and renders a source-linked history in a local web interface. Do not add an LLM, audio, GitHub access, cloud hosting, multi-user accounts or a vector database.

## Work items (in order)

### Task 1 - Foundation

- Scaffold Python FastAPI project and React/Vite TypeScript frontend.
- Set up pytest, Ruff, frontend build/type check, basic CI and `.env.example`.
- Build minimal workspace/meeting/segment Pydantic schemas and in-memory demo endpoint.
- README with local run instructions and exact successful commands.

**Accept:** backend returns one fixture meeting, frontend displays its metadata, tests execute successfully without keys or network inference.

### Task 2 - Synthetic transcripts and parser

- Place the first two source meeting fixtures under `data/fixtures/project_alpha/`.
- Parse `HH:MM Person: content` and preserve line/segment IDs.
- Make imports idempotent by meeting ID and transcript hash.
- Handle malformed speaker/timestamp metadata explicitly.

**Accept:** the same file imported twice produces one canonical meeting and one set of segments.

### Task 3 - Minimal persistence

- SQLite schema and migration for workspace/meeting/transcript/segment/person.
- API for import, list meetings, inspect transcript segments.
- Database path configurability; tests use an isolated database.

**Accept:** restarting the server does not lose imported fixture data.

### Task 4 - First timeline from gold fixture

- Add commitment, event and evidence link records.
- Populate accepted facts from a curated fixture (no AI yet).
- Show a timeline card that opens the corresponding transcript span.

**Accept:** one commitment and one dependency event have correct evidence, chronological ordering and working links.

### Task 5 - Basic evidence-backed answer

- Implement deterministic answering of "What did Anna originally promise?" using structured queries.
- Show a citation that opens the correct M1 source.
- Return `insufficient_evidence` for unsupported questions.

**Accept:** passing tests verify both a supported and an unsupported answer.

## Ready-to-paste coding-agent prompt: START WITH TASK 1 ONLY

```text
We are starting MeetFlow, a low-budget, local-first, open-source
agentic meeting-history application. Its defining feature is versioned,
evidence-backed commitments and decisions across multiple meetings.

Read README.md, AGENTS.md, docs/01_product_and_scope.md,
docs/02_information_model_and_provenance.md,
docs/03_architecture_and_agent_design.md, and
this first-sprint document before changing anything.

Implement ONLY Task 1 (Foundation). First propose the smallest runnable
Python/FastAPI + React/TypeScript/Vite scaffold, schemas, API contract,
frontend screen, and tests. Do not add LangGraph, Ollama, any API calls,
audio transcription, external integrations, subscriptions or cloud services.
Use fictional meeting text only. Keep the fixture-backed app fully offline.

After implementing, run tests, type checks and build if available. Report
exact commands, actual results and failures, list files changed, explain
why each module exists, and give manual verification instructions. Do not
start Task 2 without explicit approval.
```

## Architectural decisions (proposed/accepted)

| ID | Decision | Status | Reason |
| --- | --- | --- | --- |
| ADR-001 | Evidence-linked, versioned project memory is the product | Accepted | Distinct from meeting summarizers |
| ADR-002 | Synthetic text transcripts before audio | Accepted | Isolate hardest AI problem first |
| ADR-003 | Append-only commitment changes and review history | Accepted | Preserve the past and enable audit |
| ADR-004 | Source evidence and reason-status on every assertion | Accepted | Avoid confident hallucinated causality |
| ADR-005 | React + FastAPI modular monolith | Proposed default | Hiring relevance and simplicity |
| ADR-006 | SQLite + FTS5 before vector/graph DB | Proposed default | Local cheap structured retrieval |
| ADR-007 | Human review on ambiguous linkage and external writes | Accepted | Accuracy and safe execution |
| ADR-008 | Model provider interchangeable; fixture mode always available | Accepted | Cost control and testability |
| ADR-009 | LangGraph only once resumable approval workflow exists | Deferred | Avoid needless framework complexity |
| ADR-010 | Free coding-agent option first; Anthropic subscription optional | Recommended | No premature expense |
| ADR-011 | GitHub integration after robust evidence and Q&A | Accepted | Protect focus |
| ADR-012 | Local single-user first; no public hosting of meeting data | Accepted | Simpler privacy/security |

## Decisions to revisit only after the MVP

- Audio recording input and diarization model selection.
- Role-based permissions and team-sharing semantics.
- Semantic search provider and embedding storage.
- GitHub/Linear/Jira integrations and OAuth flows.
- Desktop installer or hosted web version.
- Spanish/Catalan-specific extraction and date evaluation.
