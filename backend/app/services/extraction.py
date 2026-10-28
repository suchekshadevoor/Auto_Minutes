import json
import time
from google import genai
from google.genai import errors
from app.core.config import GEMINI_API_KEY
from app.schemas.meeting import MeetingRecord
from app.services.verification import verify_record

client = genai.Client(api_key=GEMINI_API_KEY)

EXTRACTION_SYSTEM_PROMPT = """You are a meeting analysis assistant. You will be given a meeting transcript.
Extract the following information and respond with ONLY a valid JSON object, no other text:

{
  "summary": "concise 2-4 sentence summary of the meeting",
  "participants": ["names of people who spoke, if identifiable"],
  "decisions": [
    {
      "text": "the decision made",
      "confidence": 0.0 to 1.0,
      "source_snippet": "the exact sentence(s) from the transcript this was extracted from"
    }
  ],
  "action_items": [
    {
      "task": "what needs to be done",
      "owner": "person responsible, or 'unassigned' if unclear",
      "deadline": "deadline if mentioned, else null",
      "priority": "high, medium, or low",
      "confidence": 0.0 to 1.0,
      "source_snippet": "the exact sentence(s) this was extracted from"
    }
  ],
  "open_questions": ["unresolved questions raised in the meeting"],
  "risks": ["risks or concerns mentioned"]
}

Rules:
- confidence should reflect how explicitly stated the item was in the transcript (1.0 = stated directly and clearly, lower = inferred or ambiguous)
- source_snippet must be an actual quote from the transcript, not a paraphrase
- If a field has no relevant items, use an empty list
- Respond with ONLY the JSON object, no markdown code fences, no explanation
"""

RETRYABLE_CODES = {429, 500, 503, 504}


def _generate_with_retry(prompt: str, max_attempts: int = 4):
    delay = 2
    for attempt in range(1, max_attempts + 1):
        try:
            return client.models.generate_content(
                model="gemini-3.8-flash",
                contents=prompt,
            )
        except errors.APIError as e:
            # Only retry temporary failures, and give up on the last attempt
            if e.code not in RETRYABLE_CODES or attempt == max_attempts:
                raise
            time.sleep(delay)
            delay *= 2


def extract_meeting_record(transcript: str) -> MeetingRecord:
    response = _generate_with_retry(
        f"{EXTRACTION_SYSTEM_PROMPT}\n\nMeeting transcript:\n\n{transcript}"
    )

    raw_text = response.text.strip()

    # Safety net in case the model wraps output in markdown fences despite instructions
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`")
        if raw_text.startswith("json"):
            raw_text = raw_text[4:].strip()

    data = json.loads(raw_text)
    record = MeetingRecord(**data)
    return verify_record(record, transcript)