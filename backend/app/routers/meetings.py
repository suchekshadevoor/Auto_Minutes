from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.extraction import extract_meeting_record
from app.schemas.meeting import MeetingRecord

router = APIRouter(prefix="/meetings", tags=["meetings"])


class TranscriptInput(BaseModel):
    transcript: str


@router.post("/extract", response_model=MeetingRecord)
def extract_meeting(input: TranscriptInput):
    if not input.transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript cannot be empty")

    try:
        record = extract_meeting_record(input.transcript)
        return record
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {str(e)}")