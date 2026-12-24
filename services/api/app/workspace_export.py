"""Local, provenance-preserving workspace export formats."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from .activity_graph import build_activity_graph
from .models import CommitmentModel, MeetingModel, WorkspaceModel


def build_workspace_export(
    session: Session, workspace: WorkspaceModel
) -> dict[str, object]:
    meetings = session.scalars(
        select(MeetingModel)
        .where(MeetingModel.workspace_id == workspace.id)
        .order_by(MeetingModel.started_at, MeetingModel.id)
    ).all()
    commitments = session.scalars(
        select(CommitmentModel)
        .where(CommitmentModel.workspace_id == workspace.id)
        .order_by(CommitmentModel.id)
    ).all()
    return {
        "workspace": {"id": workspace.id, "name": workspace.name},
        "meetings": [
            {
                "id": meeting.id,
                "title": meeting.title,
                "started_at": meeting.started_at.isoformat(),
                "timezone": meeting.timezone,
                "segment_count": sum(
                    len(transcript.segments) for transcript in meeting.transcripts
                ),
            }
            for meeting in meetings
        ],
        "commitments": [
            {
                "id": commitment.id,
                "topic": commitment.topic.label,
                "action": commitment.action,
                "current_owner": (
                    commitment.owner.display_name if commitment.owner else None
                ),
                "current_due_date": commitment.current_due_date,
                "current_status": commitment.current_status,
                "events": [
                    {
                        "id": event.id,
                        "type": event.event_type,
                        "meeting_id": event.meeting_id,
                        "actor": event.actor.display_name if event.actor else None,
                        "old": json.loads(event.old_json),
                        "new": json.loads(event.new_json),
                        "reason_status": event.reason_status,
                        "reason_text": event.reason_text,
                        "review_state": event.review_state,
                        "evidence": [
                            {
                                "segment_id": link.segment_id,
                                "quote": link.quoted_span or link.segment.raw_text,
                            }
                            for link in event.evidence_links
                        ],
                    }
                    for event in sorted(
                        commitment.events, key=lambda item: item.sequence
                    )
                    if event.review_state == "accepted"
                ],
            }
            for commitment in commitments
        ],
        "activity_graph": build_activity_graph(session, workspace.id).model_dump(
            mode="json"
        ),
    }


def render_workspace_markdown(payload: dict[str, object]) -> str:
    workspace = payload["workspace"]
    lines = [
        f"# {workspace['name']}",
        "",
        f"Workspace ID: `{workspace['id']}`",
        "",
        "## Meetings",
        "",
    ]
    for meeting in payload["meetings"]:
        lines.append(
            f"- **{meeting['title']}** ({meeting['started_at']}) — "
            f"{meeting['segment_count']} segments"
        )
    lines.extend(["", "## Commitments", ""])
    for commitment in payload["commitments"]:
        lines.extend(
            [
                f"### {commitment['topic']}: {commitment['action']}",
                "",
                f"- Status: **{commitment['current_status']}**",
                f"- Owner: {commitment['current_owner'] or 'Unknown'}",
                f"- Due: {commitment['current_due_date'] or 'Unknown'}",
                "",
            ]
        )
        for event in commitment["events"]:
            lines.append(
                f"- **{event['type']}** in `{event['meeting_id']}` — "
                f"reason: {event['reason_status']}"
            )
            for evidence in event["evidence"]:
                lines.append(
                    f"  - `{evidence['segment_id']}`: “{evidence['quote']}”"
                )
        lines.append("")
    return "\n".join(lines) + "\n"
