# 06 - Roadmap: build reliable project memory in vertical slices

The project is intentionally ordered around **cross-meeting reasoning**, not around recording audio. Each milestone should deliver something visible and testable.

## Milestone 0 - Local foundation - Done

- Git repo, root docs, AGENTS.md, Python and React scaffolds, tests, type checks, CI basic workflow.
- `Workspace`, `Meeting`, `Transcript`, `Segment` schemas and fixture parser.
- One simple API to import a synthetic text transcript and list segments.

**Definition of done:** local backend/frontend start, tests pass, source text/metadata can be inspected. No paid API.

## Milestone 1 - Deterministic historical record - Done

- Add Person, Topic, Commitment, CommitmentEvent and EvidenceLink tables.
- Import the Project Alpha fixture with manually annotated gold events.
- Build the initial topic timeline for pagination with visible source links.
- Implement idempotent import and current-state projection.

**Definition of done:** importing four meetings yields one coherent, chronological pagination history. Reimport duplicates nothing.

**Implemented (Task 6):** four Project Alpha transcripts; six accepted source-linked
pagination events; due-date replay/projection (December 4 -> December 10);
repeat import/restart safety; timeline evidence navigation for every meeting.
This is manually curated gold history, not AI extraction. Verified test results
are tracked in CI; proposal extraction and review are implemented below.

## Milestone 2 - Reviewable AI extraction - In progress

- Add provider-neutral extraction interface; fixture provider as default.
- Optional local/BYOK structured extraction with Pydantic validation.
- Review queue: accept/reject/edit proposed commitment and decision events.
- Track extraction model/run metadata, evidence and reviewer corrections.

**Definition of done:** ambiguous owner/due date is flagged rather than invented. No extracted proposal overwrites accepted history.

**Implemented so far:** provider-neutral contracts, strict proposal validation,
the deterministic fixture provider, persisted extraction runs and evidence links,
review-state/audit APIs, and a frontend review queue. Optional local/BYOK model
adapters and proposal-to-timeline linking remain for this milestone.

## Milestone 3 - Cross-meeting linking and change detection - Done

- Candidate matching to existing commitments/topics/persons.
- Suggested change types: due, owner, status, reversal, dependency.
- Explicit vs unconfirmed vs unknown explanations.
- Per-person timeline; per-topic decision history.

**Definition of done:** handles Anna/Andreu scenario, shows correct original/new values, and does not invent an unsupported causal story.

**Implemented:** deterministic canonical matching for people, topics, and
commitments; chronological due-date and status comparison; conservative owner,
dependency, reversal, and new-commitment suggestions; explicit,
inferred-unconfirmed, and unknown reason classification; API and review-queue
visibility for the analysis; and read-only person/topic timelines. End-to-end
Anna/Andreu acceptance coverage verifies the original/revised dates and rejects
unsupported causal promotion.

## Milestone 4 - Evidence-backed natural-language questions - Done

- Start with deterministic queries over accepted events (who/what/when).
- Add structured retrieval + FTS5 for free-form text lookup.
- Optional model-generated explanation from a bounded evidence bundle.
- Citation resolver, out-of-scope filtering, insufficient-evidence behavior.

**Definition of done:** the documented golden question set passes a manually reviewed evaluation; every displayed claim has a valid source segment.

**Implemented:** deterministic answers for the original promise, delay
explanation, and meeting-two-to-four comparison questions; workspace-scoped
SQLite FTS5 segment search; citation resolution and workspace checks; safe
unsupported-question handling; and a frontend search/citation view. The final
golden evaluation covers the documented supported and partial questions without
inventing decisions, ownership, or causal claims. Optional model-generated
explanations remain deferred.

## Milestone 5 - Actual recording support - In progress

- Import audio with file size/duration limits, locally transcribe with faster-whisper.
- Preserve segment timestamps and map source viewer to audio playback.
- Optional speaker diarization only after text pipeline is validated.
- Consent/recording disclosure, retention policy, user deletion controls.

**Definition of done:** a short authorized sample recording produces editable transcript text with timestamps; unsupported voices/speakers stay unlabeled.

**Implemented so far:** consent-gated local audio import with size, type, and
duration limits; hashed local storage; idempotent recording metadata; a fixture
transcription provider; an optional faster-whisper adapter; and timestamped
transcript segments with unknown speakers. Audio playback, timestamp navigation,
and append-only transcript corrections are also implemented. Retention metadata,
explicit confirmed deletion, and an injected-only remote transcription boundary
are implemented. Speaker diarization remains intentionally deferred.

## Milestone 6 - Review-before-action workflow - Complete

- Review extracted proposals with evidence before accepting them as work.
- Create internal project actions from accepted proposals.
- Manage action title, topic, owner, deadline, and lifecycle status inside MeetFlow.
- Preserve append-only action history and source citations.
- Defer GitHub, Jira, Linear, and other external integrations until the internal
  workflow is trusted.

**Implemented so far:** accepted proposals create one idempotent internal action
with evidence; rejected proposals create no action; action edits and status
transitions are append-only and workspace-scoped; and action history is exposed
through the API. The frontend review queue and internal action list expose the
same evidence, editing, status, and history workflow. External integrations
remain deferred.

**Definition of done:** a user can review an evidence-linked proposal, accept it
as an internal action, edit and track it, and inspect its complete history without
any external API call or fabricated owner/deadline.

## Milestone 7 - Downloadable release and portfolio polish - Core complete

- One-command local startup or Docker Compose after technical validation.
- Seeded demo workspace (synthetic only), screenshot or video demo, README and architecture diagram.
- Cross-platform install test and clear local data path/deletion.
- Benchmarks with accuracy/failure metrics and candid limitations.

**Implemented so far:** root startup and demo-reset scripts, migration bootstrap,
frontend loading, error, and empty-state handling, release documentation, CI
migration checks, release hygiene, and a deterministic evaluation report. Linux
local verification is complete; Windows/macOS installation verification and an
optional screenshot/video demo remain manual follow-up work.

**Definition of done:** a new developer can install and run the sample without credentials, and verify timelines + Q&A without internet-based inference.

## Feature gates to prevent scope creep

**Do not begin audio, cloud hosting, multi-user access, complex diarization, Teams bot integration, graph DB or multi-agent swarm** until the cross-meeting timeline and four sample questions work from synthetic transcripts.

## Anti-goal: optimizing for a good screenshot only

A visual demo without provenance, test cases, or trustworthy change attribution is less impressive than a less flashy app that can explain the history correctly. Tests and evidence links are core product features, not optional polish.
