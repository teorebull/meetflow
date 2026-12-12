# 02 - Information model, timelines, and evidence provenance

## Fundamental rule

**Raw meeting statements are evidence. Extracted commitments are interpretations. Historical changes are separate, versioned records.** Do not collapse these into one mutable "task summary" column.

## Core entities

| Entity | Important fields | Notes |
| --- | --- | --- |
| Workspace | `id`, `name`, `created_at` | Project boundary; single user in MVP |
| Person | `id`, `display_name`, `aliases` | Canonical identity; unknown allowed |
| Meeting | `id`, `workspace_id`, `title`, `started_at`, `timezone`, `sequence` | Explicit metadata; ordering is deterministic |
| Transcript | `id`, `meeting_id`, `source_hash`, `version`, `source_type` | Preserve provenance on reimport/correction |
| Segment | `id`, `transcript_id`, `speaker_person_id?`, `raw_text`, `start_ms?`, `end_ms?`, `line_start?`, `line_end?` | Stable evidence identifier; offsets optional for text |
| Topic | `id`, `label`, `aliases`, `workspace_id` | Topic identity is not inferred solely from similar wording |
| Claim | `id`, `kind`, `topic_id?`, `actor_id?`, `value_json`, `status`, `model_run_id?` | Proposed or accepted interpretation of source |
| EvidenceLink | `id`, `claim_id`, `segment_id`, `role`, `quoted_span` | Source supports, contradicts, or contextualizes |
| Commitment | `id`, `topic_id`, `created_at`, `created_by`, `current_status` (projection) | Stable entity whose changes accumulate |
| CommitmentEvent | `id`, `commitment_id`, `event_type`, `meeting_id`, `actor_id?`, `old_json`, `new_json`, `reason_status`, `reason_text?`, `review_state`, `sequence` | Append-only history; revision or correction is a new event |
| Decision | `id`, `topic_id`, `status` | Distinct from a commitment/task |
| DecisionEvent | `id`, `decision_id`, `event_type`, `evidence` | Explicit adoption/reversal/supersession |
| Relation | `id`, `source_id`, `target_id`, `type`, `evidence`, `status` | e.g. `blocked_by`, `revises`, `supersedes`, `possibly_related` |
| ReviewAction | `id`, `actor`, `target_id`, `action`, `previous_state`, `new_state`, `timestamp` | Human review trail |
| ModelRun | `id`, `provider`, `model`, `prompt_version`, `cost_estimate`, `status` | Auditable, optional inference |

A relational database is enough: meetings, events, claims, and evidence links form a *logical knowledge graph* without requiring Neo4j.

## Typed classifications

- `kind`: `commitment`, `decision`, `blocker`, `objection`, `proposal`, `status_update`, `question`.
- `review_state`: `proposed`, `accepted`, `rejected`, `needs_review`.
- `reason_status`: `explicit`, `inferred_unconfirmed`, `unknown`.
- `relation_type`: `same_commitment`, `updates`, `reverses`, `depends_on`, `blocks`, `references`, `possibly_related`.
- `event_type`: `created`, `owner_changed`, `due_date_changed`, `status_changed`, `blocked`, `unblocked`, `completed`, `canceled`, `corrected`.

**Not every mention creates a commitment:** "we might add pagination" is not Anna's promise. An objection is not automatically a final decision. A deadline shift is not necessarily a decision reversal.

## Proposed structured extraction output

The LLM (when configured) produces a *candidate* record, never a direct DB mutation:

```json
{
  "kind": "commitment",
  "actor_alias": "Anna",
  "topic_label": "API pagination",
  "action": "implement pagination",
  "due_date": "2026-12-04",
  "due_date_is_explicit": true,
  "source_segment_ids": ["alpha-m1-s002"],
  "reason_status": "unknown",
  "reason_text": null,
  "proposed_update_of": null,
  "model_confidence": null,
  "review_state": "proposed"
}
```

`model_confidence` is optional internal metadata, not a calibrated probability. Deterministic validation must ensure the source segment IDs exist, dates parse, people belong to the same workspace, and linked events are chronologically coherent. A model hallucinating a valid-looking JSON object is still a failure.

## Example: three consecutive meetings

- **M1 (Dec 1):** Anna: "I'll finish the API pagination by Friday." Date resolved against M1 locale/timezone to **Dec 4, 2026**.
- **M2 (Dec 3):** Andreu: "Authentication must be ready before we can test the pagination changes." This suggests a dependency, **not** by itself a proven cause for missing the deadline.
- **M3 (Dec 7):** Anna: "Because authentication is still blocked, I'll move pagination to Thursday." New due date **Dec 10, 2026**; reason is **explicit** in M3 and can reference M2 for dependency context.

A timeline should show:

```text
2026-12-01  COMMITMENT CREATED          due=Dec 4        source=M1:s002
2026-12-03  DEPENDENCY IDENTIFIED      auth prerequisite source=M2:s004
2026-12-07  DEADLINE CHANGED          Dec 4 -> Dec 10 source=M3:s003
                                    explicit reason=M3:s003
```

If M3 had said only "I need until Thursday," store the changed date but show **reason unknown**, regardless of what M2 discussed.

## Provenance and answering

An answer is a list of supported assertions with source references. For example:

```json
{
  "question": "Why was pagination delayed?",
  "answer_status": "supported",
  "sentences": [
    {
      "text": "Anna moved the target from December 4 to December 10.",
      "evidence_segment_ids": ["alpha-m1-s002", "alpha-m3-s003"]
    },
    {
      "text": "She explicitly attributed the change to authentication not being ready.",
      "evidence_segment_ids": ["alpha-m3-s003"]
    }
  ],
  "limitations": ["The statements do not independently verify the technical root cause."]
}
```

The UI resolves `evidence_segment_ids` into clickable transcript spans. Validation rejects claims with missing/out-of-scope references. Do not count the model's paraphrase as evidence.

## Chronology and correctness

- Store `meeting.started_at` in UTC **and** supplied original timezone. A date relative to "Friday" is resolved using the **meeting's** time, not the date of import or today's date.
- Meeting sequence is explicit for the demo. When dates conflict, show the conflict and request review.
- Duplicate imports: hash transcript bytes + meeting identity; return a safe idempotent result or a reviewed new revision, not duplicated history.
- Reprocessing after prompt upgrades creates a new `ModelRun` and a proposal set; it must not rewrite accepted commitments automatically.
- Corrections are new reviewer events that reference the original extraction. Do not silently erase the erroneous proposal.
- Unknown speaker/owner stays unknown until linked with evidence or by a human.

## Retrieval strategy

1. Filter by workspace and permissions.
2. Search `Topic`, `Person`, `CommitmentEvent`, `DecisionEvent` by structured fields.
3. Search raw `Segment` text using SQLite FTS5 when needed.
4. Expand to neighboring segments and chronological events.
5. Generate a constrained response from actual retrieved evidence.
6. Validate citations; if no adequate evidence, abstain.

Embeddings may later help match paraphrases and related topics, but cannot replace canonical IDs or version history.
