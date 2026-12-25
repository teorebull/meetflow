"""SQLAlchemy persistence models for imported meeting evidence."""

from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for MeetFlow persistence models."""


class WorkspaceModel(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    meetings: Mapped[list["MeetingModel"]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan"
    )
    people: Mapped[list["PersonModel"]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan"
    )


class PersonModel(Base):
    __tablename__ = "people"
    __table_args__ = (UniqueConstraint("workspace_id", "id"),)

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)

    workspace: Mapped[WorkspaceModel] = relationship(back_populates="people")
    segments: Mapped[list["SegmentModel"]] = relationship(
        back_populates="speaker_person"
    )


class MeetingModel(Base):
    __tablename__ = "meetings"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    started_at: Mapped[datetime] = mapped_column(nullable=False)
    timezone: Mapped[str] = mapped_column(String(100), nullable=False)

    workspace: Mapped[WorkspaceModel] = relationship(back_populates="meetings")
    transcripts: Mapped[list["TranscriptModel"]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )
    recordings: Mapped[list["RecordingModel"]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )


class RecordingModel(Base):
    __tablename__ = "recordings"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    meeting_id: Mapped[str] = mapped_column(
        ForeignKey("meetings.id"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    consent_confirmed: Mapped[bool] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    retention_until: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    meeting: Mapped[MeetingModel] = relationship(back_populates="recordings")


class TranscriptModel(Base):
    __tablename__ = "transcripts"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    meeting_id: Mapped[str] = mapped_column(
        ForeignKey("meetings.id"), nullable=False, index=True
    )
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)

    meeting: Mapped[MeetingModel] = relationship(back_populates="transcripts")
    segments: Mapped[list["SegmentModel"]] = relationship(
        back_populates="transcript", cascade="all, delete-orphan"
    )


class SegmentModel(Base):
    __tablename__ = "segments"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    transcript_id: Mapped[str] = mapped_column(
        ForeignKey("transcripts.id"), nullable=False, index=True
    )
    speaker_person_id: Mapped[str | None] = mapped_column(
        ForeignKey("people.id"), nullable=True
    )
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_timestamp_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    transcript: Mapped[TranscriptModel] = relationship(back_populates="segments")
    speaker_person: Mapped[PersonModel | None] = relationship(
        back_populates="segments"
    )


class TranscriptCorrectionModel(Base):
    __tablename__ = "transcript_corrections"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    recording_id: Mapped[str] = mapped_column(
        ForeignKey("recordings.id"), nullable=False, index=True
    )
    segment_id: Mapped[str] = mapped_column(
        ForeignKey("segments.id"), nullable=False, index=True
    )
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_text: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_speaker_person_id: Mapped[str | None] = mapped_column(
        ForeignKey("people.id"), nullable=True
    )
    editor: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    recording: Mapped["RecordingModel"] = relationship()
    segment: Mapped[SegmentModel] = relationship()
    corrected_speaker_person: Mapped["PersonModel | None"] = relationship(
        foreign_keys=[corrected_speaker_person_id]
    )


class TopicModel(Base):
    __tablename__ = "topics"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(255), nullable=False)

    commitments: Mapped[list["CommitmentModel"]] = relationship(
        back_populates="topic"
    )


class CommitmentModel(Base):
    __tablename__ = "commitments"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    topic_id: Mapped[str] = mapped_column(ForeignKey("topics.id"), nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    current_owner_person_id: Mapped[str | None] = mapped_column(
        ForeignKey("people.id"), nullable=True
    )
    current_due_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    current_status: Mapped[str] = mapped_column(String(50), nullable=False)

    topic: Mapped[TopicModel] = relationship(back_populates="commitments")
    events: Mapped[list["CommitmentEventModel"]] = relationship(
        back_populates="commitment", cascade="all, delete-orphan"
    )
    owner: Mapped[PersonModel | None] = relationship()


class CommitmentEventModel(Base):
    __tablename__ = "commitment_events"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    commitment_id: Mapped[str] = mapped_column(
        ForeignKey("commitments.id"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    meeting_id: Mapped[str] = mapped_column(
        ForeignKey("meetings.id"), nullable=False
    )
    actor_id: Mapped[str | None] = mapped_column(
        ForeignKey("people.id"), nullable=True
    )
    old_json: Mapped[str] = mapped_column(Text, nullable=False)
    new_json: Mapped[str] = mapped_column(Text, nullable=False)
    reason_status: Mapped[str] = mapped_column(String(50), nullable=False)
    reason_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_state: Mapped[str] = mapped_column(String(50), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)

    commitment: Mapped[CommitmentModel] = relationship(back_populates="events")
    meeting: Mapped[MeetingModel] = relationship()
    actor: Mapped[PersonModel | None] = relationship(foreign_keys=[actor_id])
    evidence_links: Mapped[list["EvidenceLinkModel"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )


class EvidenceLinkModel(Base):
    __tablename__ = "evidence_links"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    commitment_event_id: Mapped[str] = mapped_column(
        ForeignKey("commitment_events.id"), nullable=False, index=True
    )
    segment_id: Mapped[str] = mapped_column(
        ForeignKey("segments.id"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    quoted_span: Mapped[str | None] = mapped_column(Text, nullable=True)

    event: Mapped[CommitmentEventModel] = relationship(back_populates="evidence_links")
    segment: Mapped[SegmentModel] = relationship()


class ExtractionRunModel(Base):
    __tablename__ = "extraction_runs"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    proposals: Mapped[list["ExtractionProposalModel"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class ExtractionProposalModel(Base):
    __tablename__ = "extraction_proposals"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("extraction_runs.id"), nullable=False, index=True
    )
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    actor_alias: Mapped[str | None] = mapped_column(String(255), nullable=True)
    topic_label: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    due_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    due_date_is_explicit: Mapped[bool] = mapped_column(nullable=False)
    reason_status: Mapped[str] = mapped_column(String(50), nullable=False)
    reason_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_update_of: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    model_confidence: Mapped[float | None] = mapped_column(nullable=True)
    review_state: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    original_json: Mapped[str] = mapped_column(Text, nullable=False)
    current_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)

    run: Mapped[ExtractionRunModel] = relationship(back_populates="proposals")
    evidence_links: Mapped[list["ProposalEvidenceLinkModel"]] = relationship(
        back_populates="proposal", cascade="all, delete-orphan"
    )
    review_actions: Mapped[list["ReviewActionModel"]] = relationship(
        back_populates="proposal", cascade="all, delete-orphan"
    )
    project_action: Mapped["ProjectActionModel | None"] = relationship(
        back_populates="source_proposal", uselist=False
    )


class ProposalEvidenceLinkModel(Base):
    __tablename__ = "proposal_evidence_links"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(
        ForeignKey("extraction_proposals.id"), nullable=False, index=True
    )
    segment_id: Mapped[str] = mapped_column(
        ForeignKey("segments.id"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    quoted_span: Mapped[str | None] = mapped_column(Text, nullable=True)

    proposal: Mapped[ExtractionProposalModel] = relationship(
        back_populates="evidence_links"
    )
    segment: Mapped[SegmentModel] = relationship()


class ReviewActionModel(Base):
    __tablename__ = "review_actions"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(
        ForeignKey("extraction_proposals.id"), nullable=False, index=True
    )
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    previous_state: Mapped[str] = mapped_column(String(50), nullable=False)
    new_state: Mapped[str] = mapped_column(String(50), nullable=False)
    payload_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    proposal: Mapped[ExtractionProposalModel] = relationship(
        back_populates="review_actions"
    )


class ProjectActionModel(Base):
    """An accepted, internally managed project action."""

    __tablename__ = "project_actions"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id"), nullable=False, index=True
    )
    source_proposal_id: Mapped[str] = mapped_column(
        ForeignKey("extraction_proposals.id"), nullable=False, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    topic_label: Mapped[str] = mapped_column(String(255), nullable=False)
    owner_person_id: Mapped[str | None] = mapped_column(
        ForeignKey("people.id"), nullable=True
    )
    due_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)

    source_proposal: Mapped[ExtractionProposalModel] = relationship(
        back_populates="project_action"
    )
    owner: Mapped[PersonModel | None] = relationship()
    events: Mapped[list["ProjectActionEventModel"]] = relationship(
        back_populates="action", cascade="all, delete-orphan"
    )


class ProjectActionEventModel(Base):
    """Append-only audit event for an internal project action."""

    __tablename__ = "project_action_events"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    action_id: Mapped[str] = mapped_column(
        ForeignKey("project_actions.id"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    old_json: Mapped[str] = mapped_column(Text, nullable=False)
    new_json: Mapped[str] = mapped_column(Text, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    action: Mapped[ProjectActionModel] = relationship(back_populates="events")
