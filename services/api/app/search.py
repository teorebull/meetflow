"""Local SQLite full-text search over immutable transcript segments."""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.orm import Session

FTS_TABLE = "segment_search"


def ensure_fts_index(session: Session) -> None:
    """Create the local FTS5 index when SQLite is in use."""

    bind = session.get_bind()
    if bind.dialect.name != "sqlite":
        return
    session.execute(
        text(
            "CREATE VIRTUAL TABLE IF NOT EXISTS segment_search "
            "USING fts5(segment_id UNINDEXED, raw_text)"
        )
    )


def rebuild_fts_index(session: Session) -> None:
    """Rebuild the index from canonical segments without changing evidence."""

    ensure_fts_index(session)
    if session.get_bind().dialect.name != "sqlite":
        return
    session.execute(text("DELETE FROM segment_search"))
    session.execute(
        text(
            "INSERT INTO segment_search(segment_id, raw_text) "
            "SELECT id, raw_text FROM segments"
        )
    )


def _fts_query(query: str) -> str:
    tokens = re.findall(r"[a-zA-Z0-9]+", query)
    return " AND ".join(f'"{token.replace(chr(34), "")}"' for token in tokens)


def search_segments(
    session: Session, *, workspace_id: str, query: str, limit: int = 20
) -> list[dict[str, object]]:
    """Search only segments belonging to the requested workspace."""

    ensure_fts_index(session)
    match_query = _fts_query(query)
    if not match_query or session.get_bind().dialect.name != "sqlite":
        return []
    bounded_limit = min(max(limit, 1), 100)
    rows = session.execute(
        text(
            "SELECT s.id AS segment_id, s.raw_text, s.line_number, s.timestamp_ms, "
            "p.display_name, m.id AS meeting_id, m.title, bm25(segment_search) "
            "FROM segment_search "
            "JOIN segments AS s ON s.id = segment_search.segment_id "
            "JOIN transcripts AS t ON t.id = s.transcript_id "
            "JOIN meetings AS m ON m.id = t.meeting_id "
            "LEFT JOIN people AS p ON p.id = s.speaker_person_id "
            "WHERE segment_search MATCH :match_query "
            "AND m.workspace_id = :workspace_id "
            "ORDER BY bm25(segment_search), m.started_at, s.line_number "
            "LIMIT :limit"
        ),
        {
            "match_query": match_query,
            "workspace_id": workspace_id,
            "limit": bounded_limit,
        },
    ).mappings()
    return [
        {
            "segment_id": row["segment_id"],
            "meeting_id": row["meeting_id"],
            "meeting_title": row["title"],
            "speaker": row["display_name"] or "Unknown",
            "raw_text": row["raw_text"],
            "line_number": row["line_number"],
            "timestamp_ms": row["timestamp_ms"],
        }
        for row in rows
    ]
