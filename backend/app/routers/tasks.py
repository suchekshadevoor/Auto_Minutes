from datetime import date, datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.meeting import ActionItemRecord, Meeting
from app.models.user import User
from app.schemas.meeting import ActionItemUpdate
from app.schemas.task import TaskItemOut, TaskStatsOut
from app.services.access import get_user_workspace_ids, verify_meeting_access

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def _is_overdue(item: ActionItemRecord) -> bool:
    if item.status == "done" or not item.due_date:
        return False
    try:
        due = date.fromisoformat(item.due_date[:10])
        return due < date.today()
    except ValueError:
        return False


def _to_task_out(item: ActionItemRecord, meeting: Meeting) -> TaskItemOut:
    return TaskItemOut(
        id=item.id,
        meeting_id=meeting.id,
        meeting_title=meeting.title,
        meeting_date=meeting.meeting_date,
        task=item.task,
        description=item.description,
        owner=item.owner,
        deadline=item.deadline,
        due_date=item.due_date,
        priority=item.priority,
        status=item.status,
        confirmed=item.confirmed,
        is_overdue=_is_overdue(item),
        completed_at=item.completed_at,
        source_ref=item.source_ref,
        source_snippet=item.source_snippet,
        confidence=item.confidence,
        verified=item.verified,
        created_at=item.created_at,
    )


def _query_user_tasks(db: Session, user: User) -> list[tuple[ActionItemRecord, Meeting]]:
    ws_ids = get_user_workspace_ids(db, user.id)
    stmt = select(ActionItemRecord, Meeting).join(Meeting, Meeting.id == ActionItemRecord.meeting_id).where(
        Meeting.archived == False  # noqa: E712
    )
    if ws_ids:
        stmt = stmt.where((Meeting.workspace_id.in_(ws_ids)) | (Meeting.user_id == user.id))
    else:
        stmt = stmt.where(Meeting.user_id == user.id)
    return list(db.execute(stmt.order_by(ActionItemRecord.created_at.desc())).all())


@router.get("", response_model=list[TaskItemOut])
def list_tasks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    owner: Optional[str] = Query(default=None),
    meeting_id: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    overdue_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = _query_user_tasks(db, current_user)
    tasks = [_to_task_out(item, meeting) for item, meeting in rows]

    if status_filter and status_filter != "all":
        tasks = [t for t in tasks if t.status == status_filter]
    if priority and priority != "all":
        tasks = [t for t in tasks if t.priority == priority]
    if owner and owner != "all":
        tasks = [t for t in tasks if t.owner.lower() == owner.lower()]
    if meeting_id:
        tasks = [t for t in tasks if t.meeting_id == meeting_id]
    if overdue_only:
        tasks = [t for t in tasks if t.is_overdue]
    if search:
        q = search.strip().lower()
        tasks = [
            t
            for t in tasks
            if q in t.task.lower()
            or q in t.owner.lower()
            or q in t.meeting_title.lower()
            or q in t.description.lower()
        ]
    return tasks


@router.get("/stats", response_model=TaskStatsOut)
def task_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = _query_user_tasks(db, current_user)
    items = [item for item, _ in rows]
    total = len(items)
    open_c = sum(1 for i in items if i.status == "open")
    prog_c = sum(1 for i in items if i.status == "in_progress")
    done_c = sum(1 for i in items if i.status == "done")
    overdue_c = sum(1 for i in items if _is_overdue(i))
    conf_c = sum(1 for i in items if i.confirmed)
    rate = round((done_c / total) * 100.0, 1) if total else 0.0
    return TaskStatsOut(
        total=total,
        open_count=open_c,
        in_progress_count=prog_c,
        done_count=done_c,
        overdue_count=overdue_c,
        confirmed_count=conf_c,
        completion_rate=rate,
    )


@router.patch("/{task_id}", response_model=TaskItemOut)
def update_task(
    task_id: str,
    payload: ActionItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(ActionItemRecord, task_id)
    if not item:
        raise HTTPException(status_code=404, detail="Task not found")
    meeting = verify_meeting_access(db, item.meeting_id, current_user)

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    if payload.status == "done" and not item.completed_at:
        item.completed_at = datetime.now(timezone.utc)
    elif payload.status in {"open", "in_progress"}:
        item.completed_at = None

    db.commit()
    db.refresh(item)
    return _to_task_out(item, meeting)


@router.delete("/{task_id}", status_code=204)
def delete_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(ActionItemRecord, task_id)
    if not item:
        raise HTTPException(status_code=404, detail="Task not found")
    verify_meeting_access(db, item.meeting_id, current_user)
    db.delete(item)
    db.commit()
