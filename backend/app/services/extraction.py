import json
from google import genai
from app.core.config import GEMINI_API_KEY
from app.schemas.meeting import MeetingRecord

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


def extract_meeting_record(transcript: str) -> MeetingRecord:
    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents=f"{EXTRACTION_SYSTEM_PROMPT}\n\nMeeting transcript:\n\n{transcript}",
    )

    raw_text = response.text.strip()

    # Safety net in case the model wraps output in markdown fences despite instructions
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`")
        if raw_text.startswith("json"):
            raw_text = raw_text[4:].strip()

    data = json.loads(raw_text)
    return MeetingRecord(**data)