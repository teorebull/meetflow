# 12 - Proposed UI and API contracts

These are **design targets**, not implemented endpoints. Contracts should be versioned and updated only when code changes are reviewed.

## Main screens

### Workspace overview

- Number of meetings imported, active commitments, unresolved review items.
- Recent changes ordered by meeting time and import/approval time.
- Search entry: "Ask a question about this project's history."

### Meetings

- List meeting date, title, speaker coverage, import status.
- Transcript viewer shows raw segments with stable IDs and optional timestamps.
- Click from an extracted fact to its exact segment; don't just open generic meeting summary.

### People

- Person list; selecting Anna shows her accepted active commitments and historical changes.
- Unknown ownership and alias conflicts are visible, not hidden.

### Topics / commitments

- Chronological timeline of creation, blockers, due-date changes, status updates and reversals.
- Each card contains actor, previous/new values, explanation status and evidence link.
- Review controls for incorrect link, owner or reason state.

### Ask MeetFlow

- Conversational entry + evidence-grounded answer.
- Display citation chips next to specific answer sentences, not a generic source list at the bottom.
- Differentiate `supported`, `partial`, and `insufficient_evidence` answer states.
- Allow opening source segments directly.

## Proposed REST resources (v1)

| Method | Route | Intent |
| --- | --- | --- |
| POST | `/api/v1/workspaces` | Create local workspace |
| GET | `/api/v1/workspaces/{workspace_id}` | Get workspace overview |
| POST | `/api/v1/workspaces/{workspace_id}/meetings` | Import transcript + metadata |
| GET | `/api/v1/workspaces/{workspace_id}/meetings` | List meetings |
| GET | `/api/v1/meetings/{meeting_id}/segments` | Inspect source evidence |
| GET | `/api/v1/workspaces/{workspace_id}/people` | List resolved people |
| GET | `/api/v1/workspaces/{workspace_id}/topics` | List topics |
| GET | `/api/v1/commitments/{commitment_id}/timeline` | Current state + append-only events |
| GET | `/api/v1/people/{person_id}/timeline` | Per-person view |
| POST | `/api/v1/workspaces/{workspace_id}/questions` | Evidence-backed answer |
| GET | `/api/v1/workspaces/{workspace_id}/review-items` | Proposed/ambiguous facts |
| POST | `/api/v1/review-items/{item_id}/decision` | Accept/reject/correct with audit |

Later API additions: `/uploads/audio`, `/integrations/github/preview`, `/integrations/github/execute-approved`, deletion/export endpoints, multi-user authorization.

## Example question response

```json
{
  "answer_status": "supported",
  "question": "What did Anna originally promise?",
  "sentences": [
    {
      "text": "Anna committed to implement API pagination by December 4, 2026.",
      "evidence_segment_ids": ["alpha-m1-s002"]
    }
  ],
  "limitations": [],
  "query_trace_id": "demo-query-001"
}
```

Unknown answer:

```json
{
  "answer_status": "insufficient_evidence",
  "question": "Did Marc approve the December 12 release?",
  "sentences": [],
  "limitations": ["No accepted decision or transcript segment supports that claim."],
  "query_trace_id": "demo-query-002"
}
```

## Example change card response

```json
{
  "commitment_id": "c-api-pagination",
  "event_id": "e-pagination-date-1",
  "event_type": "due_date_changed",
  "actor_id": "anna",
  "old_value": "2026-12-04",
  "new_value": "2026-12-10",
  "reason_status": "explicit",
  "reason_text": "Authentication was still blocked, according to Anna.",
  "evidence_segment_ids": ["alpha-m3-s002"],
  "review_state": "accepted",
  "meeting_id": "alpha-m3"
}
```

## Service-side checks

- Every route validates IDs and uses workspace-scoped queries.
- Unknown resources return 404; invalid payloads return 422 or appropriately documented 4xx.
- Attempts to cite missing segments return an explicit validation failure.
- A commit event with a stale previous value is rejected rather than silently overwriting the timeline.
- A repeated accepted review action is idempotent; no duplicated events.
- List endpoints paginate; imported transcript size limits are configurable.
- The UI is not the source of truth: backend checks hold even with forged requests.

## Suggested frontend components

- `WorkspaceHeader`, `MeetingImportForm`, `TranscriptViewer`, `EvidenceLink`.
- `CommitmentTimeline`, `TimelineEventCard`, `PersonTimeline`, `TopicPage`.
- `ReviewQueue`, `CandidateDiff`, `AnswerWithCitations`, `ProviderSettings` (later).

## UI statuses worth designing from day one

`idle`, `importing`, `imported`, `extracting` (later), `needs_review`, `accepted`, `error`, `no_evidence`, `insufficient_evidence`.

Avoid screens that imply the AI has verified something it only guessed.
