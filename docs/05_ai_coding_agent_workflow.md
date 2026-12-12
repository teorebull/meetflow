# 05 - AI coding-agent workflow: learn engineering while shipping

## Two different uses of "AI agent"

- **Development agent:** Antigravity, Claude Code, or another assistant changes source code in the repository.
- **MeetFlow runtime agents:** constrained extraction, identity linking, change detection, and evidence-backed Q&A logic inside the product.

A subscription to a development agent does **not** automatically pay for model API usage inside MeetFlow. Model inference pricing and subscription limits change; check each vendor before purchasing.

## Should you subscribe to Anthropic now?

**Recommendation: no, not before proving a small vertical slice.** Use the tool you already have access to for the initial scaffold and fixture-backed demo. Consider Claude Code later only if your current coding agent consistently struggles with multi-file refactors, complex testing, or reliable iterations. Evaluate quality per accepted, tested change, not the number of generated lines.

## One coding-agent task at a time

For every issue/ticket:

1. **Context:** point to `AGENTS.md`, the relevant `docs/` pages, and current code.
2. **Request a small design:** expected files, data-flow changes, edge cases, tests.
3. **Approve only the chosen scope.** Do not give "build the whole platform" prompts.
4. **Implement and test:** agent runs commands and reports genuine output.
5. **Review diffs yourself:** ownership of logic, data, failure states, security.
6. **Manual verification:** try realistic and counterexample inputs.
7. **Commit a coherent change:** ensure docs and tests reflect actual behavior.

## Suggested tooling roles

| Tool/pattern | Use |
| --- | --- |
| Repository `AGENTS.md` | Non-negotiable quality and safety rules |
| Spec Kit or structured specs | Define features and acceptance criteria before implementation |
| A coding agent | Scaffold, implement narrow changes, write tests, explain diffs |
| Python pytest | Verify deterministic domain behavior |
| Small synthetic evaluation fixtures | Verify AI extraction and linking behavior |
| GitHub Actions | Run tests on pushes/PRs once scaffold exists |
| Optional LangGraph tracing | Diagnose runtime flow once workflows have branching/review |

## Example ticket prompts

### Ticket: evidence-backed event history

```text
Read AGENTS.md, README.md, docs/02_information_model_and_provenance.md,
and the current tests. Implement only append-only commitment events and
current-state projection. Use SQLite with migrations if persistence has
already been scaffolded. An event must reference real transcript segments;
missing references are rejected. Add tests for initial creation, deadline
change, event ordering, unknown reason, and duplicate submission.
First show the proposed code changes and test plan; then implement and run
checks. Report exact commands and results. Do not add any LLM integration.
```

### Ticket: basic historical Q&A

```text
Implement a deterministic, read-only answer path for these questions:
"What did Anna originally promise?" and
"What changed between meetings 2 and 4?"
Use the synthetic Project Alpha fixture and canonical event history.
Return sentence-level evidence IDs and an explicit insufficient-evidence
status when a question cannot be answered. Do not add external model calls,
vector search, or speculative causal explanations. Include negative tests.
```

### Ticket: optional LLM extraction

```text
Add an ExtractionProvider interface with a fixture provider and one
optional provider adapter. AI output must be Pydantic-validated, must cite
existing segment IDs, and must be placed into a review queue rather than
written as accepted facts. No outbound call in fixture mode; no hardcoded
API credentials. Include a mock provider and tests for fabricated evidence,
ambiguous owner, contradictory dates, and malformed JSON.
```

## AI coding-agent rules especially important here

- A generated answer can sound authoritative while being false. Demand tests against gold answers.
- Do not let the agent reuse proprietary competitor UI code or branding.
- Never place real meeting audio/transcripts in coding-agent prompts or public repositories.
- Prevent scope creep: audio, speaker diarization, semantic search, GitHub integration and desktop installer are separate milestones.
- Ask the coding agent to explain the module boundary it changed and why; this is practice for software engineering interviews.

## Monthly subscription decision framework

Upgrade development tooling only when you can identify a measurable blocker (for example: repeated broken code changes or insufficient tool quota while doing scoped work). Do not purchase just to make the planning pack look more sophisticated.
