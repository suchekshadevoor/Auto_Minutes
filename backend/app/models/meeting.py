from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_uuid() -> str:
    return str(uuid4())


class Meeting(Base):
    """Persisted meeting workspace with multimodal transcript and structured intelligence."""

    __tablename__ = "meetings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    workspace_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    meeting_type: Mapped[str] = mapped_column(String(64), nullable=False, default="General")
    meeting_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    organization: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    agenda: Mapped[str] = mapped_column(Text, nullable=False, default="")
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="English")
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft", index=True)
    archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)

    source_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_format: Mapped[str] = mapped_column(String(32), nullable=False, default="text")
    raw_transcript: Mapped[str] = mapped_column(Text, nullable=False, default="")
    normalized_transcript: Mapped[str] = mapped_column(Text, nullable=False, default="")

    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    detailed_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    participants: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    key_topics: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    important_discussions: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    speaker_summaries: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    deadlines: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    recommendations: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)

    model_used: Mapped[str] = mapped_column(String(64), nullable=False, default="gemini-4-hydrogen")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    files: Mapped[list["MeetingFile"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="MeetingFile.created_at",
    )
    segments: Mapped[list["ContentSegment"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="ContentSegment.sort_order",
    )
    decisions: Mapped[list["DecisionItem"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="DecisionItem.sort_order",
    )
    action_items: Mapped[list["ActionItemRecord"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="ActionItemRecord.sort_order",
    )
    open_questions: Mapped[list["OpenQuestionItem"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="OpenQuestionItem.sort_order",
    )
    risks: Mapped[list["RiskItem"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="RiskItem.sort_order",
    )
    jobs: Mapped[list["ProcessingJob"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="ProcessingJob.created_at.desc()",
    )
    outputs: Mapped[list["GeneratedOutput"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="GeneratedOutput.created_at.desc()",
    )
    vector_chunks: Mapped[list["VectorChunk"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
    )


class MeetingFile(Base):
    """Uploaded multimodal file attached to a meeting."""

    __tablename__ = "meeting_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False, default="application/octet-stream")
    file_extension: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    file_category: Mapped[str] = mapped_column(String(32), nullable=False, default="text")
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="uploaded")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    meeting: Mapped["Meeting"] = relationship(back_populates="files")


class ContentSegment(Base):
    """Unified internal content representation across audio, video, documents, and images."""

    __tablename__ = "content_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_file_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("meeting_files.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    content_type: Mapped[str] = mapped_column(String(32), nullable=False, default="text")
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False)
    speaker: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    timestamp: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    start_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    end_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    page_or_slide_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_location: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    extraction_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    meeting: Mapped["Meeting"] = relationship(back_populates="segments")


class DecisionItem(Base):
    """Decision extracted from a meeting."""

    __tablename__ = "decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    owner: Mapped[str] = mapped_column(String(128), nullable=False, default="unconfirmed")
    source_ref: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    source_snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verification_method: Mapped[str] = mapped_column(String(16), nullable=False, default="unverified")
    match_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    match_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    meeting: Mapped["Meeting"] = relationship(back_populates="decisions")


class ActionItemRecord(Base):
    """Action item / task extracted from a meeting or created manually."""

    __tablename__ = "action_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    owner: Mapped[str] = mapped_column(String(128), nullable=False, default="unassigned")
    deadline: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    due_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source_ref: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    source_snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verification_method: Mapped[str] = mapped_column(String(16), nullable=False, default="unverified")
    match_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    match_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    meeting: Mapped["Meeting"] = relationship(back_populates="action_items")


class OpenQuestionItem(Base):
    """Unresolved issue or open question raised during a meeting."""

    __tablename__ = "open_questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_ref: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    source_snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verification_method: Mapped[str] = mapped_column(String(16), nullable=False, default="unverified")
    match_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    match_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    meeting: Mapped["Meeting"] = relationship(back_populates="open_questions")


class RiskItem(Base):
    """Risk or concern identified during a meeting."""

    __tablename__ = "risks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    mitigated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_ref: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    source_snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verification_method: Mapped[str] = mapped_column(String(16), nullable=False, default="unverified")
    match_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    match_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    meeting: Mapped["Meeting"] = relationship(back_populates="risks")


class ProcessingJob(Base):
    """Persistent 8-stage background processing status for a meeting."""

    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued", index=True)
    current_stage: Mapped[str] = mapped_column(String(64), nullable=False, default="upload_validation")
    stage_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_stages: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stage_logs: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    meeting: Mapped["Meeting"] = relationship(back_populates="jobs")


class GeneratedOutput(Base):
    """Persisted generated report, deck, audio summary, or video recap."""

    __tablename__ = "generated_outputs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    report_type: Mapped[str] = mapped_column(String(48), nullable=False)
    output_format: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    organization_name: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    template: Mapped[str] = mapped_column(String(48), nullable=False, default="executive")
    theme: Mapped[str] = mapped_column(String(48), nullable=False, default="navy-indigo")
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="English")
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    preview_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    meeting: Mapped["Meeting"] = relationship(back_populates="outputs")


class VectorChunk(Base):
    """Persisted text chunk and embedding vector for workspace-scoped RAG retrieval."""

    __tablename__ = "vector_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    workspace_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    meeting_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_file_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    speaker: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    timestamp: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    page_or_slide_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_location: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    embedding_json: Mapped[list[float]] = mapped_column(JSON, nullable=False, default=list)
    embedding_model: Mapped[str] = mapped_column(String(64), nullable=False, default="gemini-embedding-001")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    meeting: Mapped["Meeting"] = relationship(back_populates="vector_chunks")


class ChatMessage(Base):
    """Persisted AI Meeting Assistant conversation message with citations."""

    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    workspace_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    meeting_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations_json: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
