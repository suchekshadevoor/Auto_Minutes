from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


PriorityLevel = Literal["high", "medium", "low"]
ActionStatus = Literal["open", "in_progress", "done"]
VerificationMethod = Literal["exact", "fuzzy", "unverified", "manual"]


# ---------------------------------------------------------------------------
# LLM Structured Extraction Schemas
# ---------------------------------------------------------------------------


class ExtractedTopic(BaseModel):
    topic: str = Field(description="Topic or theme discussed")
    summary: str = Field(description="Brief 1-2 sentence summary of discussion on this topic")
    keywords: list[str] = Field(default_factory=list, description="3-6 relevant keywords")
    source_ref: str = Field(default="", description="Timestamp or page/slide reference")


class ExtractedDiscussion(BaseModel):
    topic: str = Field(description="Discussion heading")
    summary: str = Field(description="Key points, arguments, or context raised")
    participants: list[str] = Field(default_factory=list)
    source_ref: str = Field(default="", description="Timestamp or page/slide reference")


class ExtractedSpeakerSummary(BaseModel):
    speaker: str = Field(description="Speaker name or label")
    key_points: list[str] = Field(default_factory=list, description="Main points contributed")
    contribution_summary: str = Field(description="1-2 sentence summary of speaker role/input")


class ExtractedDecision(BaseModel):
    text: str = Field(description="The decision that was made")
    rationale: str = Field(default="", description="Why this decision was made if stated")
    owner: str = Field(default="unconfirmed", description="Who approved/owns it, or 'unconfirmed'")
    source_ref: str = Field(default="", description="Timestamp or page/slide reference")
    confidence: float = Field(ge=0, le=1, description="Confidence score between 0 and 1")
    source_snippet: str = Field(description="Exact verbatim quote from the meeting content")


class ExtractedActionItem(BaseModel):
    task: str = Field(description="Concrete task to be done")
    description: str = Field(default="", description="Additional task context if stated")
    owner: str = Field(default="unassigned", description="Person responsible, or 'unassigned' if unclear")
    deadline: Optional[str] = Field(default=None, description="Deadline text if explicitly stated, else null")
    due_date: Optional[str] = Field(default=None, description="ISO YYYY-MM-DD date if determinable, else null")
    priority: PriorityLevel = Field(default="medium")
    source_ref: str = Field(default="", description="Timestamp or page/slide reference")
    confidence: float = Field(ge=0, le=1, description="Confidence score between 0 and 1")
    source_snippet: str = Field(description="Exact verbatim quote from the meeting content")


class ExtractedDeadline(BaseModel):
    item: str = Field(description="Milestone or deliverable")
    deadline: str = Field(description="Stated deadline or timeframe")
    owner: str = Field(default="unassigned")
    confirmed: bool = Field(default=False)
    source_ref: str = Field(default="")


class ExtractedOpenQuestion(BaseModel):
    text: str = Field(description="Unresolved issue or open question raised")
    severity: PriorityLevel = Field(default="medium")
    source_ref: str = Field(default="")
    confidence: float = Field(ge=0, le=1, description="Confidence score between 0 and 1")
    source_snippet: str = Field(description="Exact verbatim quote from the meeting content")


class ExtractedRisk(BaseModel):
    text: str = Field(description="Risk, blocker, or concern mentioned")
    severity: PriorityLevel = Field(default="medium")
    source_ref: str = Field(default="")
    confidence: float = Field(ge=0, le=1, description="Confidence score between 0 and 1")
    source_snippet: str = Field(description="Exact verbatim quote from the meeting content")


class ExtractedRecommendation(BaseModel):
    title: str = Field(description="Recommended next step or follow-up action")
    rationale: str = Field(description="Why this follow-up helps")
    priority: PriorityLevel = Field(default="medium")


class ExtractedMeetingRecord(BaseModel):
    """Structured meeting intelligence produced by Gemini before grounding verification."""

    title: str = Field(description="Short descriptive meeting title (3-8 words)")
    summary: str = Field(description="Concise 3-4 sentence overview summary")
    detailed_summary: str = Field(description="Comprehensive structured narrative summary (2-4 paragraphs)")
    executive_summary: str = Field(description="High-level executive briefing (3-5 bullet-style sentences)")
    participants: list[str] = Field(default_factory=list)
    key_topics: list[ExtractedTopic] = Field(default_factory=list)
    important_discussions: list[ExtractedDiscussion] = Field(default_factory=list)
    speaker_summaries: list[ExtractedSpeakerSummary] = Field(default_factory=list)
    decisions: list[ExtractedDecision] = Field(default_factory=list)
    action_items: list[ExtractedActionItem] = Field(default_factory=list)
    deadlines: list[ExtractedDeadline] = Field(default_factory=list)
    open_questions: list[ExtractedOpenQuestion] = Field(default_factory=list)
    risks: list[ExtractedRisk] = Field(default_factory=list)
    recommendations: list[ExtractedRecommendation] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# API Domain Schemas
# ---------------------------------------------------------------------------


class VerificationFields(BaseModel):
    confidence: float = Field(ge=0, le=1)
    source_snippet: str = ""
    source_ref: str = ""
    verified: bool = False
    verification_method: VerificationMethod = "unverified"
    match_start: Optional[int] = None
    match_end: Optional[int] = None


class Decision(VerificationFields):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[str] = None
    text: str
    rationale: str = ""
    owner: str = "unconfirmed"
    sort_order: int = 0


class DecisionCreate(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    rationale: str = ""
    owner: str = "unconfirmed"
    source_ref: str = ""
    source_snippet: str = ""


class DecisionUpdate(BaseModel):
    text: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    rationale: Optional[str] = None
    owner: Optional[str] = None
    source_snippet: Optional[str] = None


class ActionItem(VerificationFields):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[str] = None
    meeting_id: Optional[str] = None
    task: str
    description: str = ""
    owner: str = "unassigned"
    deadline: Optional[str] = None
    due_date: Optional[str] = None
    priority: PriorityLevel = "medium"
    status: ActionStatus = "open"
    confirmed: bool = False
    completed_at: Optional[datetime] = None
    sort_order: int = 0


class ActionItemCreate(BaseModel):
    task: str = Field(min_length=1, max_length=2000)
    description: str = Field(default="", max_length=4000)
    owner: str = Field(default="unassigned", max_length=128)
    deadline: Optional[str] = Field(default=None, max_length=128)
    due_date: Optional[str] = Field(default=None, max_length=32)
    priority: PriorityLevel = "medium"
    status: ActionStatus = "open"
    confirmed: bool = True
    source_snippet: str = ""


class ActionItemUpdate(BaseModel):
    task: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    description: Optional[str] = Field(default=None, max_length=4000)
    owner: Optional[str] = Field(default=None, max_length=128)
    deadline: Optional[str] = Field(default=None, max_length=128)
    due_date: Optional[str] = Field(default=None, max_length=32)
    priority: Optional[PriorityLevel] = None
    status: Optional[ActionStatus] = None
    confirmed: Optional[bool] = None
    source_snippet: Optional[str] = None


class OpenQuestion(VerificationFields):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[str] = None
    text: str
    severity: PriorityLevel = "medium"
    resolved: bool = False
    sort_order: int = 0


class OpenQuestionCreate(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    severity: PriorityLevel = "medium"
    resolved: bool = False
    source_snippet: str = ""


class OpenQuestionUpdate(BaseModel):
    text: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    severity: Optional[PriorityLevel] = None
    resolved: Optional[bool] = None
    source_snippet: Optional[str] = None


class Risk(VerificationFields):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[str] = None
    text: str
    severity: PriorityLevel = "medium"
    mitigated: bool = False
    sort_order: int = 0


class RiskCreate(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    severity: PriorityLevel = "medium"
    mitigated: bool = False
    source_snippet: str = ""


class RiskUpdate(BaseModel):
    text: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    severity: Optional[PriorityLevel] = None
    mitigated: Optional[bool] = None
    source_snippet: Optional[str] = None


class MeetingFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    original_filename: str
    mime_type: str
    file_extension: str
    file_category: str
    size_bytes: int
    duration_seconds: float
    page_count: int
    status: str
    error_message: Optional[str] = None
    metadata_json: dict = Field(default_factory=dict)
    created_at: datetime


class ContentSegmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_file_id: Optional[str] = None
    content_type: str
    extracted_text: str
    speaker: Optional[str] = None
    timestamp: Optional[str] = None
    start_seconds: Optional[float] = None
    end_seconds: Optional[float] = None
    page_or_slide_number: Optional[int] = None
    source_location: str = ""
    extraction_confidence: float = 1.0
    sort_order: int = 0


class ProcessingJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    meeting_id: str
    status: str
    current_stage: str
    stage_index: int
    total_stages: int
    progress_percent: int
    stage_logs: list[dict] = Field(default_factory=list)
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class MeetingCreate(BaseModel):
    workspace_id: Optional[str] = None
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=4000)
    meeting_type: str = Field(default="General", max_length=64)
    meeting_date: Optional[str] = Field(default=None, max_length=32)
    organization: str = Field(default="", max_length=160)
    agenda: str = Field(default="", max_length=4000)
    language: str = Field(default="English", max_length=32)
    participants: list[str] = Field(default_factory=list)
    transcript_text: Optional[str] = None


class MeetingUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=4000)
    meeting_type: Optional[str] = Field(default=None, max_length=64)
    meeting_date: Optional[str] = Field(default=None, max_length=32)
    organization: Optional[str] = Field(default=None, max_length=160)
    agenda: Optional[str] = Field(default=None, max_length=4000)
    language: Optional[str] = Field(default=None, max_length=32)
    summary: Optional[str] = None
    detailed_summary: Optional[str] = None
    executive_summary: Optional[str] = None
    participants: Optional[list[str]] = None
    archived: Optional[bool] = None


class TranscriptInput(BaseModel):
    transcript: str = Field(min_length=1)
    title: Optional[str] = Field(default=None, max_length=255)
    meeting_date: Optional[str] = Field(default=None, max_length=32)
    save: bool = True


class RegenerateRequest(BaseModel):
    instructions: str = Field(default="", max_length=1000)
    language: Optional[str] = Field(default=None, max_length=32)


class MeetingListItem(BaseModel):
    id: str
    workspace_id: Optional[str] = None
    title: str
    description: str = ""
    meeting_type: str = "General"
    meeting_date: Optional[str] = None
    organization: str = ""
    language: str = "English"
    duration_seconds: float = 0.0
    status: str = "draft"
    archived: bool = False
    source_format: str = "text"
    participants: list[str] = Field(default_factory=list)
    files_count: int = 0
    decisions_count: int = 0
    action_items_count: int = 0
    open_action_items_count: int = 0
    outputs_count: int = 0
    created_at: datetime
    updated_at: datetime


class MeetingRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[str] = None
    workspace_id: Optional[str] = None
    title: str
    description: str = ""
    meeting_type: str = "General"
    meeting_date: Optional[str] = None
    organization: str = ""
    agenda: str = ""
    language: str = "English"
    duration_seconds: float = 0.0
    status: str = "completed"
    archived: bool = False
    source_filename: Optional[str] = None
    source_format: str = "text"
    raw_transcript: str = ""
    normalized_transcript: str = ""
    summary: str = ""
    detailed_summary: str = ""
    executive_summary: str = ""
    participants: list[str] = Field(default_factory=list)
    key_topics: list[dict] = Field(default_factory=list)
    important_discussions: list[dict] = Field(default_factory=list)
    speaker_summaries: list[dict] = Field(default_factory=list)
    deadlines: list[dict] = Field(default_factory=list)
    recommendations: list[dict] = Field(default_factory=list)
    files: list[MeetingFileOut] = Field(default_factory=list)
    segments: list[ContentSegmentOut] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    open_questions: list[OpenQuestion] = Field(default_factory=list)
    risks: list[Risk] = Field(default_factory=list)
    latest_job: Optional[ProcessingJobOut] = None
    model_used: str = "gemini-4-hydrogen"
    saved: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
