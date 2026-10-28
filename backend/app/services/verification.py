import re
from app.schemas.meeting import MeetingRecord


def _normalize(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip().lower()


def snippet_in_transcript(snippet: str, transcript: str) -> bool:
    if not snippet.strip():
        return False
    return _normalize(snippet) in _normalize(transcript)


def verify_record(record: MeetingRecord, transcript: str) -> MeetingRecord:
    for item in [*record.decisions, *record.action_items]:
        item.verified = snippet_in_transcript(item.source_snippet, transcript)
        if not item.verified:
            # An unverifiable quote can't justify high confidence
            item.confidence = min(item.confidence, 0.5)
    return record