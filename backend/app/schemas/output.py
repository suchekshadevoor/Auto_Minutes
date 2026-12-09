from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field


ReportType = Literal[
    "quick_summary",
    "detailed_summary",
    "formal_mom",
    "action_items",
    "executive_summary",
    "presentation",
    "audio_summary",
    "video_recap",
]

OutputFormat = Literal["pdf", "docx", "pptx", "txt", "mp3", "wav", "mp4"]
SummaryLength = Literal["concise", "standard", "detailed"]


class OutputGenerateRequest(BaseModel):
    report_type: ReportType = "formal_mom"
    output_format: OutputFormat = "pdf"
    title: Optional[str] = Field(default=None, max_length=255)
    organization_name: str = Field(default="", max_length=160)
    logo_data_url: Optional[str] = None
    summary_length: SummaryLength = "standard"
    language: str = Field(default="English", max_length=32)
    template: str = Field(default="executive", max_length=48)
    theme: str = Field(default="navy-indigo", max_length=48)
    sections: list[str] = Field(
        default_factory=lambda: [
            "overview",
            "summary",
            "topics",
            "discussions",
            "decisions",
            "action_items",
            "unresolved_issues",
            "recommendations",
        ]
    )


class GeneratedOutputOut(BaseModel):
    id: str
    meeting_id: str
    report_type: str
    output_format: str
    title: str
    organization_name: str
    template: str
    theme: str
    language: str
    filename: str
    mime_type: str
    size_bytes: int
    preview_text: str
    created_at: datetime
