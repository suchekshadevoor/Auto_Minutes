from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class AssistantAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    meeting_id: Optional[str] = None
    workspace_id: Optional[str] = None
    include_cross_meeting: bool = True


class CitationOut(BaseModel):
    meeting_id: str
    meeting_title: str
    speaker: Optional[str] = None
    timestamp: Optional[str] = None
    page_or_slide_number: Optional[int] = None
    source_location: str = ""
    excerpt: str
    score: float


class ChatMessageOut(BaseModel):
    id: str
    meeting_id: Optional[str] = None
    role: str
    content: str
    citations: list[CitationOut] = Field(default_factory=list)
    created_at: datetime


class AssistantAskResponse(BaseModel):
    answer: str
    grounded: bool
    citations: list[CitationOut] = Field(default_factory=list)
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
