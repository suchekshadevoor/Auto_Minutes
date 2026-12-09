import asyncio
from datetime import datetime
import json
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.meeting import (
    ActionItemRecord,
    DecisionItem,
    Meeting,
    MeetingFile,
    OpenQuestionItem,
    ProcessingJob,
    RiskItem,
)
from app.models.user import User
from app.schemas.meeting import (
    ActionItem,
    ActionItemCreate,
    ActionItemUpdate,
    ContentSegmentOut,
    Decision,
    DecisionCreate,
    DecisionUpdate,
    MeetingCreate,
    MeetingFileOut,
    MeetingListItem,
    MeetingRecord,
    MeetingUpdate,
    OpenQuestion,
    OpenQuestionCreate,
    OpenQuestionUpdate,
    ProcessingJobOut,
    RegenerateRequest,
    Risk,
    RiskCreate,
    RiskUpdate,
    TranscriptInput,
)
from app.services.access import (
    get_or_create_default_workspace,
    get_user_workspace_ids,
    verify_meeting_access,
    verify_workspace_access,
)
from app.services.extraction import extract_meeting_record
from app.services.intelligence import analyze_meeting_content
from app.services.jobs import (
    enqueue_meeting_processing,
    subscribe_meeting_events,
    unsubscribe_meeting_events,
)
from app.services.rag import index_meeting_vectors
from app.services.storage import safe_delete_path, save_upload_file

router = APIRouter(tags=["meetings"])


def _to_meeting_record(meeting: Meeting) -> MeetingRecord:
    latest_job = meeting.jobs[0] if meeting.jobs else None
    return MeetingRecord(
        id=meeting.id,
        workspace_id=meeting.workspace_id,
        title=meeting.title,
        description=meeting.description,
        meeting_type=meeting.meeting_type,
        meeting_date=meeting.meeting_date,
        organization=meeting.organization,
        agenda=meeting.agenda,
        language=meeting.language,
        duration_seconds=meeting.duration_seconds,
        status=meeting.status,
        archived=meeting.archived,
        source_filename=meeting.source_filename,
        source_format=meeting.source_format,
        raw_transcript=meeting.raw_transcript,
        normalized_transcript=meeting.normalized_transcript,
        summary=meeting.summary,
        detailed_summary=meeting.detailed_summary,
        executive_summary=meeting.executive_summary,
        participants=meeting.participants or [],
        key_topics=meeting.key_topics or [],
        important_discussions=meeting.important_discussions or [],
        speaker_summaries=meeting.speaker_summaries or [],
        deadlines=meeting.deadlines or [],
        recommendations=meeting.recommendations or [],
        files=[MeetingFileOut.model_validate(f) for f in meeting.files],
        segments=[ContentSegmentOut.model_validate(s) for s in meeting.segments],
        decisions=[Decision.model_validate(d) for d in meeting.decisions],
        action_items=[ActionItem.model_validate(a) for a in meeting.action_items],
        open_questions=[OpenQuestion.model_validate(q) for q in meeting.open_questions],
        risks=[Risk.model_validate(r) for r in meeting.risks],
        latest_job=ProcessingJobOut.model_validate(latest_job) if latest_job else None,
        model_used=meeting.model_used,
        saved=True,
        created_at=meeting.created_at,
        updated_at=meeting.updated_at,
    )


@router.post("/meetings/extract", response_model=MeetingRecord)
def quick_extract_legacy(payload: TranscriptInput):
    """Backward-compatible quick transcript extraction endpoint."""
    if not payload.transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript cannot be empty")
    try:
        return extract_meeting_record(payload.transcript)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {exc}") from exc


@router.get("/api/meetings", response_model=list[MeetingListItem])
def list_meetings(
    search: Optional[str] = Query(default=None),
    meeting_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    archived: Optional[bool] = Query(default=False),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort: str = Query(default="newest"),
    workspace_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws_ids = get_user_workspace_ids(db, current_user.id)
    stmt = select(Meeting)
    if workspace_id:
        verify_workspace_access(db, workspace_id, current_user.id)
        stmt = stmt.where(Meeting.workspace_id == workspace_id)
    elif ws_ids:
        stmt = stmt.where((Meeting.workspace_id.in_(ws_ids)) | (Meeting.user_id == current_user.id))
    else:
        stmt = stmt.where(Meeting.user_id == current_user.id)

    if archived is not None:
        stmt = stmt.where(Meeting.archived == archived)
    if meeting_type and meeting_type != "all":
        stmt = stmt.where(Meeting.meeting_type == meeting_type)
    if status_filter and status_filter != "all":
        stmt = stmt.where(Meeting.status == status_filter)
    if date_from:
        stmt = stmt.where(Meeting.meeting_date >= date_from)
    if date_to:
        stmt = stmt.where(Meeting.meeting_date <= date_to)

    if sort == "oldest":
        stmt = stmt.order_by(Meeting.created_at.asc())
    elif sort == "title":
        stmt = stmt.order_by(Meeting.title.asc())
    elif sort == "duration":
        stmt = stmt.order_by(Meeting.duration_seconds.desc())
    else:
        stmt = stmt.order_by(Meeting.created_at.desc())

    rows = list(db.scalars(stmt).all())
    if search:
        q = search.strip().lower()
        rows = [
            m
            for m in rows
            if q in (m.title or "").lower()
            or q in (m.summary or "").lower()
            or q in (m.organization or "").lower()
            or any(q in p.lower() for p in (m.participants or []))
        ]

    return [
        MeetingListItem(
            id=m.id,
            workspace_id=m.workspace_id,
            title=m.title,
            description=m.description,
            meeting_type=m.meeting_type,
            meeting_date=m.meeting_date,
            organization=m.organization,
            language=m.language,
            duration_seconds=m.duration_seconds,
            status=m.status,
            archived=m.archived,
            source_format=m.source_format,
            participants=m.participants or [],
            files_count=len(m.files),
            decisions_count=len(m.decisions),
            action_items_count=len(m.action_items),
            open_action_items_count=sum(1 for a in m.action_items if a.status != "done"),
            outputs_count=len(m.outputs),
            created_at=m.created_at,
            updated_at=m.updated_at,
        )
        for m in rows
    ]


@router.post("/api/meetings", response_model=MeetingRecord, status_code=status.HTTP_201_CREATED)
def create_meeting(
    payload: MeetingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.workspace_id:
        ws = verify_workspace_access(db, payload.workspace_id, current_user.id)
    else:
        ws = get_or_create_default_workspace(db, current_user)

    meeting = Meeting(
        workspace_id=ws.id,
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        meeting_type=payload.meeting_type.strip() or "General",
        meeting_date=payload.meeting_date or datetime.now().strftime("%Y-%m-%d"),
        organization=payload.organization.strip() or ws.organization or current_user.organization,
        agenda=payload.agenda.strip(),
        language=payload.language.strip() or "English",
        participants=[p.strip() for p in payload.participants if p.strip()],
        raw_transcript=(payload.transcript_text or "").strip(),
        normalized_transcript=(payload.transcript_text or "").strip(),
        status="draft",
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)
    return _to_meeting_record(meeting)


@router.get("/api/meetings/{meeting_id}", response_model=MeetingRecord)
def get_meeting(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    return _to_meeting_record(meeting)


@router.patch("/api/meetings/{meeting_id}", response_model=MeetingRecord)
def update_meeting(
    meeting_id: str,
    payload: MeetingUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(meeting, field, val)
    db.commit()
    db.refresh(meeting)
    return _to_meeting_record(meeting)


@router.delete("/api/meetings/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meeting(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    for f in meeting.files:
        safe_delete_path(f.storage_path)
    for o in meeting.outputs:
        safe_delete_path(o.file_path)
    db.delete(meeting)
    db.commit()


@router.post("/api/meetings/{meeting_id}/files", response_model=list[MeetingFileOut], status_code=status.HTTP_201_CREATED)
async def upload_meeting_files(
    meeting_id: str,
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")

    created: list[MeetingFile] = []
    for upload in files:
        info = await save_upload_file(upload, meeting.id)
        mf = MeetingFile(meeting_id=meeting.id, **info)
        db.add(mf)
        created.append(mf)

    db.commit()
    for mf in created:
        db.refresh(mf)
    return [MeetingFileOut.model_validate(mf) for mf in created]


@router.delete("/api/meetings/{meeting_id}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meeting_file(
    meeting_id: str,
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    mf = db.get(MeetingFile, file_id)
    if not mf or mf.meeting_id != meeting.id:
        raise HTTPException(status_code=404, detail="File not found")
    safe_delete_path(mf.storage_path)
    db.delete(mf)
    db.commit()


@router.post("/api/meetings/{meeting_id}/process", response_model=ProcessingJobOut, status_code=status.HTTP_202_ACCEPTED)
def start_meeting_processing(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    if not meeting.files and not (meeting.raw_transcript or "").strip():
        raise HTTPException(
            status_code=400,
            detail="Attach at least one file or paste transcript text before starting AI processing.",
        )

    active = db.scalar(
        select(ProcessingJob).where(
            ProcessingJob.meeting_id == meeting.id,
            ProcessingJob.status.in_(["queued", "running"]),
        )
    )
    if active:
        return ProcessingJobOut.model_validate(active)

    job = enqueue_meeting_processing(db, meeting, current_user.id)
    return ProcessingJobOut.model_validate(job)


@router.get("/api/meetings/{meeting_id}/status", response_model=Optional[ProcessingJobOut])
def get_processing_status(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    job = db.scalar(
        select(ProcessingJob)
        .where(ProcessingJob.meeting_id == meeting.id)
        .order_by(ProcessingJob.created_at.desc())
    )
    return ProcessingJobOut.model_validate(job) if job else None


@router.get("/api/meetings/{meeting_id}/events")
async def stream_processing_events(
    meeting_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    latest_job = db.scalar(
        select(ProcessingJob)
        .where(ProcessingJob.meeting_id == meeting.id)
        .order_by(ProcessingJob.created_at.desc())
    )

    loop = asyncio.get_running_loop()
    queue = subscribe_meeting_events(meeting.id, loop)

    async def event_stream():
        try:
            if latest_job:
                initial = {
                    "job_id": latest_job.id,
                    "meeting_id": meeting.id,
                    "status": latest_job.status,
                    "current_stage": latest_job.current_stage,
                    "stage_index": latest_job.stage_index,
                    "total_stages": latest_job.total_stages,
                    "progress_percent": latest_job.progress_percent,
                    "stage_logs": latest_job.stage_logs,
                    "error_message": latest_job.error_message,
                }
                yield f"data: {json.dumps(initial)}\n\n"
                if latest_job.status in {"completed", "failed"}:
                    return

            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("status") in {"completed", "failed"}:
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            unsubscribe_meeting_events(meeting.id, queue)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/api/meetings/{meeting_id}/regenerate", response_model=MeetingRecord)
def regenerate_intelligence(
    meeting_id: str,
    payload: RegenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    source_text = meeting.normalized_transcript or meeting.raw_transcript
    if not source_text.strip():
        raise HTTPException(status_code=400, detail="No transcript content available to regenerate from.")

    target_lang = payload.language or meeting.language
    extracted = analyze_meeting_content(
        source_text,
        title=meeting.title,
        meeting_type=meeting.meeting_type,
        agenda=meeting.agenda,
        language=target_lang,
        instructions=payload.instructions,
    )

    meeting.language = target_lang
    meeting.summary = extracted.summary
    meeting.detailed_summary = extracted.detailed_summary
    meeting.executive_summary = extracted.executive_summary
    meeting.key_topics = [t.model_dump() for t in extracted.key_topics]
    meeting.important_discussions = [d.model_dump() for d in extracted.important_discussions]
    meeting.speaker_summaries = [s.model_dump() for s in extracted.speaker_summaries]
    meeting.deadlines = [dl.model_dump() for dl in extracted.deadlines]
    meeting.recommendations = [r.model_dump() for r in extracted.recommendations]
    db.commit()
    db.refresh(meeting)
    index_meeting_vectors(db, meeting)
    return _to_meeting_record(meeting)


# --- Inline Workspace Item CRUD ---


@router.post("/api/meetings/{meeting_id}/decisions", response_model=Decision, status_code=201)
def add_decision(
    meeting_id: str,
    payload: DecisionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = DecisionItem(
        meeting_id=meeting.id,
        text=payload.text,
        rationale=payload.rationale,
        owner=payload.owner,
        source_ref=payload.source_ref,
        source_snippet=payload.source_snippet,
        confidence=1.0,
        verified=True,
        verification_method="manual",
        sort_order=len(meeting.decisions),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return Decision.model_validate(item)


@router.patch("/api/meetings/{meeting_id}/decisions/{decision_id}", response_model=Decision)
def update_decision(
    meeting_id: str,
    decision_id: str,
    payload: DecisionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = db.get(DecisionItem, decision_id)
    if not item or item.meeting_id != meeting.id:
        raise HTTPException(status_code=404, detail="Decision not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return Decision.model_validate(item)


@router.delete("/api/meetings/{meeting_id}/decisions/{decision_id}", status_code=204)
def delete_decision(
    meeting_id: str,
    decision_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = db.get(DecisionItem, decision_id)
    if not item or item.meeting_id != meeting.id:
        raise HTTPException(status_code=404, detail="Decision not found")
    db.delete(item)
    db.commit()


@router.post("/api/meetings/{meeting_id}/action-items", response_model=ActionItem, status_code=201)
def add_action_item(
    meeting_id: str,
    payload: ActionItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = ActionItemRecord(
        meeting_id=meeting.id,
        **payload.model_dump(),
        confidence=1.0,
        verified=True,
        verification_method="manual",
        sort_order=len(meeting.action_items),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return ActionItem.model_validate(item)


@router.patch("/api/meetings/{meeting_id}/action-items/{item_id}", response_model=ActionItem)
def update_meeting_action_item(
    meeting_id: str,
    item_id: str,
    payload: ActionItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = db.get(ActionItemRecord, item_id)
    if not item or item.meeting_id != meeting.id:
        raise HTTPException(status_code=404, detail="Action item not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    if payload.status == "done" and not item.completed_at:
        from datetime import timezone

        item.completed_at = datetime.now(timezone.utc)
    elif payload.status in {"open", "in_progress"}:
        item.completed_at = None
    db.commit()
    db.refresh(item)
    return ActionItem.model_validate(item)


@router.patch("/api/meetings/{meeting_id}/questions/{q_id}", response_model=OpenQuestion)
def update_question(
    meeting_id: str,
    q_id: str,
    payload: OpenQuestionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = db.get(OpenQuestionItem, q_id)
    if not item or item.meeting_id != meeting.id:
        raise HTTPException(status_code=404, detail="Question not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return OpenQuestion.model_validate(item)


@router.post("/api/meetings/{meeting_id}/questions", response_model=OpenQuestion, status_code=201)
def add_question(
    meeting_id: str,
    payload: OpenQuestionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = OpenQuestionItem(
        meeting_id=meeting.id,
        **payload.model_dump(),
        confidence=1.0,
        verified=True,
        verification_method="manual",
        sort_order=len(meeting.open_questions),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return OpenQuestion.model_validate(item)


@router.patch("/api/meetings/{meeting_id}/risks/{r_id}", response_model=Risk)
def update_risk(
    meeting_id: str,
    r_id: str,
    payload: RiskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = db.get(RiskItem, r_id)
    if not item or item.meeting_id != meeting.id:
        raise HTTPException(status_code=404, detail="Risk not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    return Risk.model_validate(item)


@router.post("/api/meetings/{meeting_id}/risks", response_model=Risk, status_code=201)
def add_risk(
    meeting_id: str,
    payload: RiskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = verify_meeting_access(db, meeting_id, current_user)
    item = RiskItem(
        meeting_id=meeting.id,
        **payload.model_dump(),
        confidence=1.0,
        verified=True,
        verification_method="manual",
        sort_order=len(meeting.risks),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return Risk.model_validate(item)
