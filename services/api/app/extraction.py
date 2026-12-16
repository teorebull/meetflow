"""Provider-neutral, evidence-grounded extraction contracts.

Extraction produces proposals only.  Persistence and review workflows decide
whether a proposal becomes an accepted project-memory fact.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import date
from typing import Literal, Mapping, Protocol, Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .ingestion.transcript_parser import ParsedSegment

ExtractionKind = Literal[
    "commitment",
    "decision",
    "blocker",
    "objection",
    "proposal",
    "status_update",
    "question",
]
ReasonStatus = Literal["explicit", "inferred_unconfirmed", "unknown"]
ReviewState = Literal["proposed", "accepted", "rejected", "needs_review"]


class ExtractionCandidate(BaseModel):
    """A proposed interpretation anchored to immutable transcript evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: ExtractionKind
    actor_alias: str | None = Field(default=None, min_length=1)
    topic_label: str = Field(min_length=1)
    action: str = Field(min_length=1)
    due_date: date | None = None
    due_date_is_explicit: bool = False
    source_segment_ids: tuple[str, ...] = Field(min_length=1)
    reason_status: ReasonStatus = "unknown"
    reason_text: str | None = None
    proposed_update_of: str | None = Field(default=None, min_length=1)
    model_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    review_state: ReviewState = "proposed"

    @model_validator(mode="after")
    def validate_due_date_claim(self) -> ExtractionCandidate:
        if self.due_date_is_explicit and self.due_date is None:
            raise ValueError(
                "An explicit due date claim must include a parsed due_date"
            )
        if self.reason_status == "unknown" and self.reason_text is not None:
            raise ValueError("Unknown reason status cannot include reason_text")
        return self


class ExtractionValidationError(ValueError):
    """Raised when a proposal points outside the supplied source evidence."""


def validate_evidence_references(
    candidates: Sequence[ExtractionCandidate],
    segments: Sequence[ParsedSegment],
) -> tuple[ExtractionCandidate, ...]:
    """Ensure every proposal cites an existing segment from this input batch."""

    available_ids = {segment.id for segment in segments}
    for candidate in candidates:
        missing = set(candidate.source_segment_ids) - available_ids
        if missing:
            missing_ids = ", ".join(sorted(missing))
            raise ExtractionValidationError(
                f"Proposal cites unavailable source segment(s): {missing_ids}"
            )
    return tuple(candidates)


class ExtractionProvider(Protocol):
    """Provider contract shared by fixture, local, and future BYOK adapters."""

    async def extract(
        self,
        segments: Sequence[ParsedSegment],
        context: Mapping[str, object],
    ) -> list[ExtractionCandidate]:
        """Return validated proposals without mutating project history."""


StructuredOutputGenerator = Callable[
    [list[dict[str, object]], Mapping[str, object]],
    Awaitable[object],
]


class StructuredOutputExtractionProvider:
    """Opt-in adapter for local or BYOK model gateways.

    The caller supplies the model transport, so MeetFlow does not require a
    vendor SDK, credentials, or network access. The transport must return a
    list of JSON objects, or an object containing a ``proposals`` list.
    """

    def __init__(self, generator: StructuredOutputGenerator) -> None:
        self._generator = generator

    async def extract(
        self,
        segments: Sequence[ParsedSegment],
        context: Mapping[str, object],
    ) -> list[ExtractionCandidate]:
        input_segments = [
            {
                "id": segment.id,
                "speaker": segment.speaker,
                "raw_text": segment.raw_text,
                "line_number": segment.line_number,
                "timestamp_ms": segment.timestamp_ms,
            }
            for segment in segments
        ]
        raw_output = await self._generator(input_segments, context)
        if isinstance(raw_output, dict):
            raw_output = raw_output.get("proposals")
        if not isinstance(raw_output, list):
            raise ExtractionValidationError(
                "Structured extraction output must contain a proposals list"
            )

        candidates: list[ExtractionCandidate] = []
        for index, item in enumerate(raw_output):
            if not isinstance(item, dict):
                raise ExtractionValidationError(
                    f"Proposal {index} must be a JSON object"
                )
            try:
                candidates.append(ExtractionCandidate.model_validate(item))
            except ValueError as error:
                raise ExtractionValidationError(
                    f"Proposal {index} failed validation: {error}"
                ) from error
        validate_evidence_references(candidates, segments)
        return candidates


class FixtureExtractionProvider:
    """Deterministic extractor for the synthetic Project Alpha transcripts."""

    _PROPOSALS: dict[str, ExtractionCandidate] = {
        "alpha-m1-s002": ExtractionCandidate(
            kind="commitment",
            actor_alias="Anna",
            topic_label="API pagination",
            action="Implement API pagination",
            due_date=date(2026, 12, 4),
            due_date_is_explicit=True,
            source_segment_ids=("alpha-m1-s002",),
        ),
        "alpha-m2-s002": ExtractionCandidate(
            kind="blocker",
            actor_alias="Andreu",
            topic_label="Authentication readiness",
            action=(
                "Have authentication ready before pagination can be tested end to end"
            ),
            source_segment_ids=("alpha-m2-s002",),
        ),
        "alpha-m2-s003": ExtractionCandidate(
            kind="status_update",
            actor_alias="Anna",
            topic_label="API pagination",
            action=(
                "The pagination implementation is progressing, but I have not "
                "finished it"
            ),
            source_segment_ids=("alpha-m2-s003",),
            proposed_update_of="c-api-pagination",
        ),
        "alpha-m3-s002": ExtractionCandidate(
            kind="commitment",
            actor_alias="Anna",
            topic_label="API pagination",
            action="Move the pagination deadline",
            due_date=date(2026, 12, 10),
            due_date_is_explicit=True,
            source_segment_ids=("alpha-m3-s002",),
            reason_status="explicit",
            reason_text=(
                "Anna cited blocked authentication as the reason for moving "
                "the deadline."
            ),
            proposed_update_of="c-api-pagination",
        ),
        "alpha-m4-s001": ExtractionCandidate(
            kind="status_update",
            actor_alias="Andreu",
            topic_label="Authentication readiness",
            action="Authentication is deployed and pagination can be tested end to end",
            source_segment_ids=("alpha-m4-s001",),
        ),
        "alpha-m4-s002": ExtractionCandidate(
            kind="commitment",
            actor_alias="Anna",
            topic_label="API pagination",
            action="Finish pagination",
            due_date=date(2026, 12, 10),
            due_date_is_explicit=True,
            source_segment_ids=("alpha-m4-s002",),
            proposed_update_of="c-api-pagination",
        ),
    }

    async def extract(
        self,
        segments: Sequence[ParsedSegment],
        context: Mapping[str, object],
    ) -> list[ExtractionCandidate]:
        """Extract known gold proposals in source order, with no side effects."""

        del context
        proposals = [
            self._PROPOSALS[segment.id]
            for segment in segments
            if segment.id in self._PROPOSALS
        ]
        validate_evidence_references(proposals, segments)
        return proposals
