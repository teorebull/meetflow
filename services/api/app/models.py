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

    transcript: Mapped[TranscriptModel] = relationship(back_populates="segments")
    speaker_person: Mapped[PersonModel | None] = relationship(
        back_populates="segments"
    )
