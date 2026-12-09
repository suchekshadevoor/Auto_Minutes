from app.core.config import get_settings
from app.schemas.meeting import (
    ActionItem,
    Decision,
    MeetingRecord,
    OpenQuestion,
    Risk,
)
from app.services.intelligence import analyze_meeting_content


def extract_meeting_record(transcript: str) -> MeetingRecord:
    """Extract and verify a MeetingRecord from raw transcript text."""
    settings = get_settings()
    extracted = analyze_meeting_content(transcript)
    return MeetingRecord(
        title=extracted.title,
        source_format="text",
        raw_transcript=transcript,
        normalized_transcript=transcript,
        summary=extracted.summary,
        detailed_summary=extracted.detailed_summary,
        executive_summary=extracted.executive_summary,
        participants=extracted.participants,
        key_topics=[t.model_dump() for t in extracted.key_topics],
        important_discussions=[d.model_dump() for d in extracted.important_discussions],
        speaker_summaries=[s.model_dump() for s in extracted.speaker_summaries],
        deadlines=[dl.model_dump() for dl in extracted.deadlines],
        recommendations=[r.model_dump() for r in extracted.recommendations],
        decisions=extracted.decisions,
        action_items=extracted.action_items,
        open_questions=extracted.open_questions,
        risks=extracted.risks,
        model_used=settings.gemini_model,
        saved=False,
    )
