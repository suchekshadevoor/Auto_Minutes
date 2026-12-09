from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.meeting import ChatMessage
from app.models.user import User
from app.schemas.assistant import AssistantAskRequest, AssistantAskResponse, ChatMessageOut, CitationOut
from app.services.access import get_user_workspace_ids, verify_meeting_access
from app.services.rag import ask_assistant

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/ask", response_model=AssistantAskResponse)
def ask_meeting_assistant(
    payload: AssistantAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.meeting_id:
        verify_meeting_access(db, payload.meeting_id, current_user)
    ws_ids = get_user_workspace_ids(db, current_user.id)
    return ask_assistant(
        db,
        user_id=current_user.id,
        workspace_ids=ws_ids,
        question=payload.question,
        meeting_id=payload.meeting_id,
        workspace_id=payload.workspace_id,
        include_cross_meeting=payload.include_cross_meeting,
    )


@router.get("/history", response_model=list[ChatMessageOut])
def get_chat_history(
    meeting_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(ChatMessage).where(ChatMessage.user_id == current_user.id)
    if meeting_id:
        verify_meeting_access(db, meeting_id, current_user)
        stmt = stmt.where(ChatMessage.meeting_id == meeting_id)
    rows = db.scalars(stmt.order_by(ChatMessage.created_at.asc())).all()
    return [
        ChatMessageOut(
            id=m.id,
            meeting_id=m.meeting_id,
            role=m.role,
            content=m.content,
            citations=[CitationOut(**c) for c in (m.citations_json or [])],
            created_at=m.created_at,
        )
        for m in rows
    ]


@router.delete("/history", status_code=204)
def clear_chat_history(
    meeting_id: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = delete(ChatMessage).where(ChatMessage.user_id == current_user.id)
    if meeting_id:
        stmt = stmt.where(ChatMessage.meeting_id == meeting_id)
    db.execute(stmt)
    db.commit()
