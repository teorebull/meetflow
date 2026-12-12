# 07 - Low-budget strategy, model use, and distribution

## Cost principle

The default installation should perform a meaningful demo without the user paying for a model, cloud account, or SaaS subscription. Full AI functionality may optionally use a local model or a user-supplied paid API key.

## Estimated cash cost of the initial local demo

| Component | Free/local default | Potential cost later |
| --- | --- | --- |
| Backend + UI | FastAPI, React, local host | Hosting an always-on server |
| Storage | SQLite | Cloud database/storage |
| Retrieval | SQLite FTS5 | Remote embedding/search services |
| Structured extraction | Gold fixture + deterministic baseline | Optional local or hosted LLM |
| Longitudinal linking | IDs/rules + review queue | Optional LLM matching for ambiguous cases |
| Q&A | SQL/templates on accepted history | Optional LLM-generated narratives |
| Audio | Excluded from v0.1 | CPU processing time; optional paid transcription |
| Coding agent | Existing free/paid tool | Optional Anthropic/other coding subscription |
| External actions | Disabled | Provider API rate limits, credentials, hosting |

**Cash-cost target for a fully local fixture-based v0.1: zero new recurring subscriptions.** CPU, electricity, hardware, and optional providers are still real resources. Do not claim free or unlimited hosted inference.

## Provider policy

Implement provider-specific adapters behind interfaces and expose the selected model clearly in settings. Suggested modes:

1. `fixture`: fully deterministic test/demo mode; never contacts any model service.
2. `ollama`: optional local LLM; expected performance depends on RAM, CPU and model size.
3. `remote`: optional bring-your-own-key; disabled by default, with a call/token budget.

Use a hard per-job call limit, max output tokens, and retry ceiling. Cache extracted claims keyed by transcript hash + prompt version + model ID. Never rerun paid extraction merely because a user opened a timeline.

## Anthropic subscription vs Anthropic API

A subscription used by a **coding assistant** and API usage billed by a **runtime agent** are separate purchasing decisions. Don't assume a Claude subscription includes unlimited model calls from MeetFlow. Confirm current product entitlements, caps and pricing directly with the vendor before purchase.

Decision rule: only subscribe to an additional coding agent after the existing assistant cannot reliably complete narrowly scoped, verified implementation tickets.

## Keeping model use efficient

- Parse and normalize transcript segments deterministically.
- Use one extraction pass per meeting, not one call per sentence.
- Use SQL/rules to resolve known people, prior commitments and dates.
- Run an LLM only for ambiguous semantic matching or explanatory synthesis.
- Keep a source-bounded retrieval window with segment IDs instead of sending entire meeting archives.
- Use compact typed responses and strict validation.
- Store run metrics and estimated provider cost (where available).
- Do not auto-retry infinitely or hide fallback errors.

## Distribution options

**First:** GitHub repo + local web app (`frontend + backend + SQLite`) with sample data.  
**Next:** Docker Compose for one-command setup once the app is stable.  
**Later:** bundled desktop installer if users without developer tools are a target audience.  
**Only if justified:** hosted demo using exclusively synthetic data; avoid placing real meeting data in public demos.

Release must include:

- install/start/stop/delete instructions;
- a sample workspace with fabricated meetings;
- no API keys needed for fixture mode;
- provider configuration documented separately;
- model inference/privacy warning;
- attribution/licenses for bundled dependencies and models;
- data export and deletion path.

## Budget stop signs

Do not buy cloud resources, credits, an Anthropic plan, a vector database, premium transcription, or hosting to solve a problem that can first be verified with four synthetic transcripts.
