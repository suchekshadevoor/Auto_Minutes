import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import logging
from pathlib import Path
from threading import Lock, Thread
from typing import Optional
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.models.meeting import (
    ActionItemRecord,
    ContentSegment,
    DecisionItem,
    Meeting,
    MeetingFile,
    OpenQuestionItem,
    ProcessingJob,
    RiskItem,
)
from app.models.user import Notification
from app.services.intelligence import analyze_meeting_content
from app.services.multimodal import (
    ExtractedSegmentData,
    extract_file_content,
    format_unified_transcript,
    parse_transcript_text_into_segments,
)
from app.services.rag import index_meeting_vectors

logger = logging.getLogger(__name__)

STAGES = [
    ("upload_validation", "Upload validation", 10),
    ("file_extraction", "File extraction", 22),
    ("speech_transcription", "Speech transcription", 40),
    ("document_image_processing", "Document and image processing", 55),
    ("speaker_organization", "Speaker organization", 65),
    ("ai_analysis", "AI analysis", 80),
    ("intelligence_generation", "Meeting intelligence generation", 92),
    ("output_preparation", "Output preparation", 100),
]

_subscribers_lock = Lock()
_subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = defaultdict(list)


def subscribe_meeting_events(meeting_id: str, loop: asyncio.AbstractEventLoop) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue()
    with _subscribers_lock:
        _subscribers[meeting_id].append((loop, q))
    return q


def unsubscribe_meeting_events(meeting_id: str, q: asyncio.Queue) -> None:
    with _subscribers_lock:
        items = _subscribers.get(meeting_id, [])
        _subscribers[meeting_id] = [(lp, queue) for (lp, queue) in items if queue is not q]


def _publish_job_event(meeting_id: str, payload: dict) -> None:
    with _subscribers_lock:
        listeners = list(_subscribers.get(meeting_id, []))
    for loop, q in listeners:
        try:
            loop.call_soon_threadsafe(q.put_nowait, payload)
        except Exception:
            pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _update_job_stage(db, job: ProcessingJob, stage_idx: int, stage_status: str, message: str) -> None:
    key, label, pct = STAGES[stage_idx - 1]
    logs = list(job.stage_logs or [])
    entry = {
        "stage": key,
        "label": label,
        "stage_index": stage_idx,
        "status": stage_status,
        "message": message,
        "timestamp": _utc_now().isoformat(),
    }
    # Update existing entry for same stage if present, else append
    replaced = False
    for i, existing in enumerate(logs):
        if existing.get("stage") == key:
            logs[i] = entry
            replaced = True
            break
    if not replaced:
        logs.append(entry)

    job.current_stage = key
    job.stage_index = stage_idx
    job.progress_percent = pct if stage_status == "completed" else max(0, pct - 5)
    job.stage_logs = logs
    db.commit()
    db.refresh(job)

    _publish_job_event(
        job.meeting_id,
        {
            "job_id": job.id,
            "meeting_id": job.meeting_id,
            "status": job.status,
            "current_stage": job.current_stage,
            "stage_index": job.stage_index,
            "total_stages": job.total_stages,
            "progress_percent": job.progress_percent,
            "stage_logs": job.stage_logs,
            "error_message": job.error_message,
        },
    )


def _run_pipeline_sync(meeting_id: str, job_id: str, user_id: str) -> None:
    SessionLocal = get_session_factory()
    db = SessionLocal()
    settings = get_settings()

    try:
        meeting = db.get(Meeting, meeting_id)
        job = db.get(ProcessingJob, job_id)
        if not meeting or not job:
            return

        job.status = "running"
        job.started_at = _utc_now()
        meeting.status = "processing"
        db.commit()

        files = list(
            db.scalars(select(MeetingFile).where(MeetingFile.meeting_id == meeting_id).order_by(MeetingFile.created_at)).all()
        )
        has_raw_text = bool((meeting.raw_transcript or "").strip())

        # Stage 1: Upload validation
        _update_job_stage(db, job, 1, "running", f"Validating {len(files)} attached file(s) and transcript input...")
        if not files and not has_raw_text:
            raise ValueError("No files or transcript text found to process for this meeting.")
        for f in files:
            p = Path(f.storage_path)
            if not p.exists():
                raise FileNotFoundError(f"Stored file missing: {f.original_filename}")
        _update_job_stage(db, job, 1, "completed", f"Validated {len(files)} file(s) successfully.")

        # Stage 2: File extraction setup
        _update_job_stage(db, job, 2, "running", "Preparing multimodal extraction queue...")
        all_segments: list[ExtractedSegmentData] = []
        if has_raw_text:
            all_segments.extend(
                parse_transcript_text_into_segments(meeting.raw_transcript, source_name="Pasted Transcript")
            )
        media_files = [f for f in files if f.file_category in {"audio", "video"}]
        doc_files = [f for f in files if f.file_category not in {"audio", "video"}]
        _update_job_stage(
            db,
            job,
            2,
            "completed",
            f"Queued {len(media_files)} audio/video file(s) and {len(doc_files)} document/image file(s).",
        )

        # Stage 3: Speech transcription
        _update_job_stage(
            db,
            job,
            3,
            "running",
            f"Transcribing {len(media_files)} audio/video recording(s)..." if media_files else "No audio/video files to transcribe; continuing.",
        )
        total_duration = 0.0
        for f in media_files:
            f.status = "processing"
            db.commit()
            res = extract_file_content(
                Path(f.storage_path),
                f.file_category,
                f.mime_type,
                f.id,
                f.original_filename,
                meeting.language,
            )
            f.duration_seconds = res.duration_seconds
            f.metadata_json = res.metadata
            f.status = "processed"
            total_duration += res.duration_seconds
            all_segments.extend(res.segments)
            db.commit()
        if total_duration > 0:
            meeting.duration_seconds = total_duration
            db.commit()
        _update_job_stage(
            db,
            job,
            3,
            "completed",
            f"Processed {len(media_files)} audio/video file(s) ({round(total_duration / 60.0, 1)} min)." if media_files else "Skipped audio transcription (text/document meeting).",
        )

        # Stage 4: Document and image processing
        _update_job_stage(
            db,
            job,
            4,
            "running",
            f"Extracting text, tables, and OCR from {len(doc_files)} file(s)..." if doc_files else "No additional documents/images to parse.",
        )
        for f in doc_files:
            f.status = "processing"
            db.commit()
            res = extract_file_content(
                Path(f.storage_path),
                f.file_category,
                f.mime_type,
                f.id,
                f.original_filename,
                meeting.language,
            )
            f.page_count = res.page_count
            f.metadata_json = res.metadata
            f.status = "processed"
            all_segments.extend(res.segments)
            db.commit()
        _update_job_stage(db, job, 4, "completed", f"Extracted content from {len(doc_files)} document/image file(s).")

        # Stage 5: Speaker organization & unified context
        _update_job_stage(db, job, 5, "running", "Organizing speakers, timestamps, and unified meeting context...")
        db.execute(delete(ContentSegment).where(ContentSegment.meeting_id == meeting.id))
        for idx, seg in enumerate(all_segments):
            db.add(
                ContentSegment(
                    meeting_id=meeting.id,
                    source_file_id=seg.source_file_id,
                    content_type=seg.content_type,
                    extracted_text=seg.extracted_text,
                    speaker=seg.speaker,
                    timestamp=seg.timestamp,
                    start_seconds=seg.start_seconds,
                    end_seconds=seg.end_seconds,
                    page_or_slide_number=seg.page_or_slide_number,
                    source_location=seg.source_location,
                    extraction_confidence=seg.extraction_confidence,
                    sort_order=idx,
                )
            )
        unified_text = format_unified_transcript(all_segments)
        if not unified_text:
            raise ValueError("No readable text or speech content could be extracted from the uploaded inputs.")
        meeting.normalized_transcript = unified_text
        if not meeting.raw_transcript:
            meeting.raw_transcript = unified_text
        if files:
            cats = sorted({f.file_category for f in files})
            meeting.source_format = "multimodal" if len(cats) > 1 else cats[0]
            meeting.source_filename = ", ".join(f.original_filename for f in files[:3])
        db.commit()
        _update_job_stage(db, job, 5, "completed", f"Unified {len(all_segments)} attributed content segment(s).")

        # Stage 6: AI analysis
        _update_job_stage(db, job, 6, "running", "Running AI analysis across unified meeting context...")
        extracted = analyze_meeting_content(
            unified_text,
            title=meeting.title,
            meeting_type=meeting.meeting_type,
            agenda=meeting.agenda,
            language=meeting.language,
        )
        _update_job_stage(db, job, 6, "completed", "AI semantic extraction and quote verification finished.")

        # Stage 7: Meeting intelligence generation
        _update_job_stage(db, job, 7, "running", "Persisting structured intelligence, decisions, and action items...")
        if not meeting.title or meeting.title.startswith("Untitled"):
            meeting.title = extracted.title
        meeting.summary = extracted.summary
        meeting.detailed_summary = extracted.detailed_summary
        meeting.executive_summary = extracted.executive_summary

        merged_participants = list(dict.fromkeys([*(meeting.participants or []), *extracted.participants]))
        meeting.participants = merged_participants
        meeting.key_topics = [t.model_dump() for t in extracted.key_topics]
        meeting.important_discussions = [d.model_dump() for d in extracted.important_discussions]
        meeting.speaker_summaries = [s.model_dump() for s in extracted.speaker_summaries]
        meeting.deadlines = [dl.model_dump() for dl in extracted.deadlines]
        meeting.recommendations = [r.model_dump() for r in extracted.recommendations]
        meeting.model_used = settings.gemini_model

        db.execute(delete(DecisionItem).where(DecisionItem.meeting_id == meeting.id))
        db.execute(delete(ActionItemRecord).where(ActionItemRecord.meeting_id == meeting.id))
        db.execute(delete(OpenQuestionItem).where(OpenQuestionItem.meeting_id == meeting.id))
        db.execute(delete(RiskItem).where(RiskItem.meeting_id == meeting.id))

        for i, d in enumerate(extracted.decisions):
            db.add(DecisionItem(meeting_id=meeting.id, **d.model_dump(exclude={"id", "sort_order"}), sort_order=i))
        for i, a in enumerate(extracted.action_items):
            db.add(ActionItemRecord(meeting_id=meeting.id, **a.model_dump(exclude={"id", "meeting_id", "completed_at", "sort_order"}), sort_order=i))
        for i, q in enumerate(extracted.open_questions):
            db.add(OpenQuestionItem(meeting_id=meeting.id, **q.model_dump(exclude={"id", "sort_order"}), sort_order=i))
        for i, r in enumerate(extracted.risks):
            db.add(RiskItem(meeting_id=meeting.id, **r.model_dump(exclude={"id", "sort_order"}), sort_order=i))
        db.commit()
        _update_job_stage(
            db,
            job,
            7,
            "completed",
            f"Saved {len(extracted.decisions)} decision(s) and {len(extracted.action_items)} action item(s).",
        )

        # Stage 8: Output preparation & RAG indexing
        _update_job_stage(db, job, 8, "running", "Indexing meeting knowledge into RAG vector store...")
        db.refresh(meeting)
        chunk_count = index_meeting_vectors(db, meeting)

        meeting.status = "completed"
        job.status = "completed"
        job.completed_at = _utc_now()
        db.commit()

        if user_id:
            db.add(
                Notification(
                    user_id=user_id,
                    meeting_id=meeting.id,
                    kind="success",
                    title="Meeting Intelligence Ready",
                    message=f"'{meeting.title}' finished processing with {len(extracted.action_items)} action item(s) and {chunk_count} indexed RAG chunks.",
                )
            )
            db.commit()

        _update_job_stage(db, job, 8, "completed", f"Ready! Indexed {chunk_count} semantic chunks for AI Assistant & exports.")

    except Exception as exc:
        logger.exception("Processing pipeline failed for meeting %s: %s", meeting_id, exc)
        db.rollback()
        meeting = db.get(Meeting, meeting_id)
        job = db.get(ProcessingJob, job_id)
        if meeting:
            meeting.status = "failed"
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            job.completed_at = _utc_now()
        if user_id and meeting:
            db.add(
                Notification(
                    user_id=user_id,
                    meeting_id=meeting.id,
                    kind="error",
                    title="Processing Failed",
                    message=f"'{meeting.title}' failed during processing: {str(exc)[:240]}",
                )
            )
        db.commit()
        if job:
            _publish_job_event(
                meeting_id,
                {
                    "job_id": job.id,
                    "meeting_id": meeting_id,
                    "status": "failed",
                    "current_stage": job.current_stage,
                    "stage_index": job.stage_index,
                    "total_stages": job.total_stages,
                    "progress_percent": job.progress_percent,
                    "stage_logs": job.stage_logs,
                    "error_message": job.error_message,
                },
            )
    finally:
        db.close()


def enqueue_meeting_processing(db, meeting: Meeting, user_id: str) -> ProcessingJob:
    """Create a persistent ProcessingJob and start background execution."""
    job = ProcessingJob(
        meeting_id=meeting.id,
        status="queued",
        current_stage=STAGES[0][0],
        stage_index=0,
        total_stages=len(STAGES),
        progress_percent=0,
        stage_logs=[],
    )
    meeting.status = "queued"
    db.add(job)
    db.commit()
    db.refresh(job)

    worker = Thread(target=_run_pipeline_sync, args=(meeting.id, job.id, user_id), daemon=True)
    worker.start()
    return job
