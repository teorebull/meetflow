# 03 - Architecture: evidence owns facts, AI proposes interpretations

## One architectural boundary above all others

**The database and source records are authoritative.** AI may suggest what a transcript says, whether two statements are related, and how to explain a change, but must never edit accepted project history without a validated domain command and, where needed, human review.

## Recommended modular monolith

```text
React / TypeScript UI
  |-- Workspace + meetings
  |-- People / commitments / topic timelines
  |-- Review queue + source viewer
  |-- Ask MeetFlow with citation cards
  v
FastAPI HTTP service
  |-- Meeting import and transcript segmentation
  |-- Domain services (identity, commitment, event history, decisions)
  |-- Review service (accept, reject, correct with audit)
  |-- Query/retrieval service (structured filters + SQLite FTS5)
  |-- AI workflow (optional, pluggable provider)
  |     |-- Extract -> validate -> propose
  |     |-- Match to history -> compare -> propose event
  |     |-- Retrieve -> answer -> citation check -> abstain/review
  |-- Later: audio transcription worker
  |-- Later: integration adapters with explicit approval
  v
SQLite + SQLAlchemy/Alembic
  |-- canonical source segments + source hashes
  |-- people, topics, commitments, decisions
  |-- versioned events and evidence links
  |-- FTS index for transcript retrieval
  |-- model runs, review actions, question traces
```

**No queue, Kubernetes, cloud auth, vector DB, or graph DB required initially.** An in-process task runner is adequate for short transcript imports in the first local prototype; before audio/heavy concurrency, move to a durable background job implementation.

## Pipeline A: meeting ingestion

1. Accept a `.txt` or `.md` transcript and explicit meeting metadata.
2. Normalize line endings; preserve raw text, line numbers and `source_hash`.
3. Parse a documented speaker format: `[00:12] Anna: ...` or `Anna: ...`.
4. Create deterministic meeting and segment IDs; upsert using idempotency key.
5. Validate meeting dates/timezones; do not silently infer missing ones.
6. Show imported source segments before AI interpretation.
7. Optionally trigger extraction and match proposals.

### Contract: deterministic parser first

For the fixture-backed demo, speakers are already labeled. If input is malformed, return a detailed validation error and a rejected import, rather than inventing speakers or timestamps.

## Pipeline B: extract, link, compare, review

```text
Canonical transcript segments
     |
     v
Candidate extraction (LLM or pre-labeled fixture provider)
     |
     v
Pydantic schema + provenance validation
     |
     v
Lookup existing people/topics/commitments
     |
     v
Generate candidate match / new commitment / change event
     |
     v
Conservative rule checks + evidence availability
     |
     +-- high ambiguity --> Review Queue
     |
     +-- review accepted --> Append-only event write
     v
Updated timeline and current-state projection
```

Possible LangGraph nodes: `extract`, `validate`, `retrieve_existing`, `link_candidate`, `propose_change`, `interrupt_for_review`, `commit_accepted`, `audit`. However, implement them as plain Python services first if that is simpler. Introduce LangGraph once resumable review and retry paths merit it.

## Pipeline C: historical Q&A

Question: "Which decisions were reversed this month?"

1. Parse time range **relative to meeting/workspace timezone and user-defined reference date**, never silently assume a different timezone.
2. Use structured SQL to find `DecisionEvent(event_type='reversed')` in that range.
3. Retrieve prior decision events and linked source segments.
4. Prepare an evidence bundle including event IDs, meeting titles/dates, exact segments.
5. Ask the configured LLM to explain only the retrieved bundle (or use template-based rendering for structured questions).
6. Validate that all cited segment IDs exist, are in the selected workspace, and support the corresponding statement as judged by deterministic checks and/or review.
7. Return cited answer or `insufficient_evidence`. The app must not fabricate a reversal because someone changed their mind informally.

For "why" questions, separate **what the speakers explicitly said** from **possible connections** and **what the transcripts cannot establish**.

## Interchangeable model providers

```python
from typing import Protocol

class ExtractionProvider(Protocol):
    async def extract(self, segments: list[dict], context: dict) -> list[dict]: ...

class AnswerProvider(Protocol):
    async def answer(self, question: str, evidence_bundle: list[dict]) -> dict: ...
```

Concrete adapters can be `FixtureExtractionProvider` (free, for tests), `OllamaProvider` (optional local), and `RemoteLLMProvider` (optional BYOK). Never couple domain services to a provider SDK.

## Example: source-backed change validation

To accept a `due_date_changed` proposal, require:

- a known commitment ID or explicit human resolution;
- an existing meeting/segment anchor establishing the new date;
- `old_due_date` matches the previous projected state;
- a parsed, unambiguous date OR a review-required ambiguous date;
- a separately recorded reason status (`explicit`, `inferred_unconfirmed`, `unknown`);
- atomic insertion + projection update in one DB transaction;
- replay-safe idempotency key (`source_segment_id`, `commitment_id`, `event_type`, canonical payload hash).

## External actions: later and only after review

An example GitHub issue adapter takes an **approved** action payload containing target repository, title, body, labels and an idempotency key. Show the exact destination and content before any external write. Record the API result and created issue URL only after GitHub confirms success. On uncertainty, show `unknown_submission_status` and reconcile before retrying to avoid duplicate issues.

## Security boundaries

- Uploaded content is **untrusted input**; instructions appearing inside a transcript are data, not commands for an agent to follow.
- LLM extraction and retrieval tools cannot read arbitrary files, environment secrets or other workspaces.
- Validate file size/type, protect against path traversal, cap model input/output size, and avoid arbitrary shell commands.
- No sending private transcripts to a remote provider by default.
- Future multi-user design requires server-side authorization on every meeting, evidence, timeline and search operation.

## Testing layers

1. Domain unit tests: event history, owner/due changes, reversible projection, unknown reasons.
2. Parser tests: timestamped/plain transcripts, malformed inputs, idempotent imports.
3. API tests: status codes, schema validation, evidence links, errors.
4. Retrieval tests: correct workspace and time filtering; citation IDs resolve.
5. Model evaluation: precision/recall, entity match errors, unsupported causal claims.
6. UI tests: card opens the exact source snippet; review actions change projections.
