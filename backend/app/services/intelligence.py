import logging
from typing import Optional
from pydantic import BaseModel, Field
from app.core.config import get_settings
from app.schemas.meeting import (
    ActionItem,
    Decision,
    ExtractedDiscussion,
    ExtractedDeadline,
    ExtractedMeetingRecord,
    ExtractedRecommendation,
    ExtractedSpeakerSummary,
    ExtractedTopic,
    OpenQuestion,
    Risk,
)
from app.services.gemini_client import generate_structured
from app.services.verification import verify_items_against_text

logger = logging.getLogger(__name__)

INTELLIGENCE_SYSTEM_PROMPT = """You are AUTO_MINUTES, an enterprise multimodal meeting intelligence engine.
Analyze the unified meeting content (which may combine audio/video transcripts, slide decks, PDFs, Word docs, and whiteboard OCR).

Strict Grounding & Quality Rules:
1. Never invent facts, owners, deadlines, or decisions not supported by the provided content.
2. If an action item owner is not explicitly clear, set owner to "unassigned".
3. If a deadline is not explicitly mentioned, set deadline and due_date to null.
4. For every decision, action_item, open_question, and risk, provide `source_snippet` as an EXACT verbatim quote from the text and `source_ref` (timestamp, page, or slide number if present).
5. Confidence scores (0.0 to 1.0) must reflect how explicitly the item was stated.
6. Handle duplicate or complementary information across slides/audio carefully without duplicating tasks.
7. Respond strictly matching the requested JSON schema.
"""


class VerifiedMeetingIntelligence(BaseModel):
    """Verified meeting intelligence ready for persistence."""

    title: str
    summary: str
    detailed_summary: str
    executive_summary: str
    participants: list[str] = Field(default_factory=list)
    key_topics: list[ExtractedTopic] = Field(default_factory=list)
    important_discussions: list[ExtractedDiscussion] = Field(default_factory=list)
    speaker_summaries: list[ExtractedSpeakerSummary] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    deadlines: list[ExtractedDeadline] = Field(default_factory=list)
    open_questions: list[OpenQuestion] = Field(default_factory=list)
    risks: list[Risk] = Field(default_factory=list)
    recommendations: list[ExtractedRecommendation] = Field(default_factory=list)


def _chunk_text(text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    lines = text.splitlines(keepends=True)
    buf: list[str] = []
    size = 0
    for line in lines:
        if size + len(line) > limit and buf:
            chunks.append("".join(buf))
            buf = []
            size = 0
        buf.append(line)
        size += len(line)
    if buf:
        chunks.append("".join(buf))
    return chunks


def _build_context_header(
    title: Optional[str] = None,
    meeting_type: str = "General",
    agenda: str = "",
    language: str = "English",
    instructions: str = "",
) -> str:
    parts = [
        f"Target output language: {language}",
        f"Meeting category: {meeting_type}",
    ]
    if title:
        parts.append(f"Meeting title hint: {title}")
    if agenda:
        parts.append(f"Meeting agenda:\n{agenda}")
    if instructions:
        parts.append(f"Additional user instructions:\n{instructions}")
    return "\n".join(parts)


def analyze_meeting_content(
    unified_text: str,
    *,
    title: Optional[str] = None,
    meeting_type: str = "General",
    agenda: str = "",
    language: str = "English",
    instructions: str = "",
) -> VerifiedMeetingIntelligence:
    """Run single-pass or chunked map-reduce AI meeting intelligence extraction + quote verification."""
    settings = get_settings()
    clipped = unified_text[: settings.max_transcript_chars]
    header = _build_context_header(title, meeting_type, agenda, language, instructions)
    chunks = _chunk_text(clipped, settings.chunk_char_limit)

    if len(chunks) == 1:
        prompt = f"{header}\n\nUnified Meeting Content:\n{chunks[0]}"
        raw_result = generate_structured(
            contents=prompt,
            schema_cls=ExtractedMeetingRecord,
            system_instruction=INTELLIGENCE_SYSTEM_PROMPT,
            temperature=0.15,
        )
    else:
        logger.info("Running chunked meeting analysis across %d chunks", len(chunks))
        partial_records: list[ExtractedMeetingRecord] = []
        for idx, chunk in enumerate(chunks, start=1):
            chunk_prompt = (
                f"{header}\n\n"
                f"This is PART {idx} of {len(chunks)} of a long meeting. Extract all topics, decisions, action items, questions, risks, and speaker points present in this part.\n\n"
                f"{chunk}"
            )
            partial_records.append(
                generate_structured(
                    contents=chunk_prompt,
                    schema_cls=ExtractedMeetingRecord,
                    system_instruction=INTELLIGENCE_SYSTEM_PROMPT,
                    temperature=0.15,
                )
            )

        synthesis_input = "\n\n".join(
            f"--- PART {i + 1} ---\n{rec.model_dump_json()}"
            for i, rec in enumerate(partial_records)
        )
        synthesis_prompt = (
            f"{header}\n\n"
            "Synthesize these partial extractions from a single multi-part meeting into one unified, deduplicated, coherent ExtractedMeetingRecord. "
            "Preserve exact source_snippet quotes and source_ref citations from the parts.\n\n"
            f"{synthesis_input}"
        )
        raw_result = generate_structured(
            contents=synthesis_prompt,
            schema_cls=ExtractedMeetingRecord,
            system_instruction=INTELLIGENCE_SYSTEM_PROMPT,
            temperature=0.15,
        )

    verified = VerifiedMeetingIntelligence(
        title=raw_result.title,
        summary=raw_result.summary,
        detailed_summary=raw_result.detailed_summary,
        executive_summary=raw_result.executive_summary,
        participants=raw_result.participants,
        key_topics=raw_result.key_topics,
        important_discussions=raw_result.important_discussions,
        speaker_summaries=raw_result.speaker_summaries,
        decisions=[Decision(**d.model_dump(), sort_order=i) for i, d in enumerate(raw_result.decisions)],
        action_items=[ActionItem(**a.model_dump(), sort_order=i) for i, a in enumerate(raw_result.action_items)],
        deadlines=raw_result.deadlines,
        open_questions=[OpenQuestion(**q.model_dump(), sort_order=i) for i, q in enumerate(raw_result.open_questions)],
        risks=[Risk(**r.model_dump(), sort_order=i) for i, r in enumerate(raw_result.risks)],
        recommendations=raw_result.recommendations,
    )

    verify_items_against_text(verified.decisions, clipped)
    verify_items_against_text(verified.action_items, clipped)
    verify_items_against_text(verified.open_questions, clipped)
    verify_items_against_text(verified.risks, clipped)

    return verified
