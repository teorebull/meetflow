# MeetFlow - Coding-agent instructions

Read `README.md`, the relevant `docs/*.md`, and current source code before editing. This repo initially contains only a planning pack. Never claim features exist until you have implemented and verified them.

## Product contract

- Local-first, open-source meeting-to-project-memory application, **not merely a summarizer**.
- Core feature: versioned person/topic timelines with exact evidence from multiple meetings.
- Answers to natural-language questions require traceable source citations.
- "Reason" may be `explicit`, `inferred_unconfirmed`, or `unknown`. Never silently promote an inferred relationship into fact.
- Missing owner, deadline, speaker, or outcome remains null/unknown. Never fabricate details.
- Synthetic fixtures are the only test/demo input until authorized real data is available.

## Data and architecture contract

1. Source transcripts/segments are **immutable evidence**; corrections preserve lineage.
2. Store canonical meeting IDs, speaker/participant IDs, timestamps, offsets, raw text, transcript version/hash, and source references.
3. A proposed extracted claim is not automatically an accepted fact. Track `proposed`, `accepted`, `rejected`, and `needs_review` states.
4. Store commitment change events append-only. Current state is a projection; previous state must remain recoverable.
5. Every answer sentence that asserts a meeting fact must reference >=1 valid, accessible evidence segment; no invented citations.
6. Keep matching and causality conservative. Repeated topics do not prove that a new statement updates a prior commitment.
7. Separate deterministic domain logic from probabilistic LLM suggestions. Validate all structured model output with types and rule checks.
8. Build simple deterministic and fixture-driven baselines before introducing hosted models or complex orchestration.
9. Use SQLite/FTS5 first; do not require a vector DB, knowledge graph DB, or microservices for the MVP.
10. Document date/time resolution explicitly (meeting timezone, "Friday", "next week", ambiguous owners).

## Engineering contract

- Python: type hints, Pydantic for request/model validation, SQLAlchemy + Alembic if persistence is implemented, pytest, Ruff.
- TypeScript: strict mode, small React components, type-safe API contracts, test important UI transitions.
- Add positive, negative, and idempotency tests for imports and changed commitments.
- Prefer independent service boundaries, simple APIs, and explicit error states.
- Never report tests as passed unless they were actually executed and passed.
- Never upload private data to a remote model, indexer, telemetry platform, or external endpoint without explicit authorization.
- Never commit `.env`, API keys, OAuth secrets, real recordings, or real people's sensitive information.
- Never send emails, create GitHub issues, publish data, or grant access without explicit user review and confirmation of exact destination and content.

## Working with a coding agent

Before a multi-file change: show scope, design, files, risks, and tests. Implement one milestone/task only. Review changes and run relevant commands. Report results and remaining failures. Do not invent missing specifications or silently expand scope.

Do **not** add autonomous web browsing, meeting bot capture, transcription, diarization, integration credentials, cloud accounts, or distributed execution during the initial sprint.

## Initial command

Implement only **Task 1 - Foundation** in `docs/09_first_sprint_and_decision_log.md`. Do not implement future milestone tasks unless the user explicitly authorizes them.
