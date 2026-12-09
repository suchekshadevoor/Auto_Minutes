from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.meeting import ActionItemRecord, Meeting
from app.models.user import Notification, User
from app.schemas.settings import NotificationOut
from app.services.access import get_user_workspace_ids

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _sync_deadline_reminders(db: Session, user: User) -> None:
    """Create in-app notifications for confirmed overdue or due-soon tasks if enabled."""
    if user.settings and not user.settings.deadline_reminders:
        return

    ws_ids = get_user_workspace_ids(db, user.id)
    stmt = select(ActionItemRecord, Meeting).join(Meeting, Meeting.id == ActionItemRecord.meeting_id).where(
        ActionItemRecord.status != "done",
        ActionItemRecord.due_date.is_not(None),
    )
    if ws_ids:
        stmt = stmt.where((Meeting.workspace_id.in_(ws_ids)) | (Meeting.user_id == user.id))
    else:
        stmt = stmt.where(Meeting.user_id == user.id)

    today = date.today()
    soon = today + timedelta(days=2)
    existing_titles = set(
        db.scalars(select(Notification.title).where(Notification.user_id == user.id)).all()
    )

    for task, meeting in db.execute(stmt).all():
        try:
            due = date.fromisoformat((task.due_date or "")[:10])
        except ValueError:
            continue
        if due <= soon:
            tag = "Overdue Task" if due < today else "Upcoming Deadline"
            title = f"{tag}: {task.task[:64]}"
            if title not in existing_titles:
                db.add(
                    Notification(
                        user_id=user.id,
                        meeting_id=meeting.id,
                        kind="warning" if due < today else "info",
                        title=title,
                        message=f"Due {task.due_date} • Owner: {task.owner} • Meeting: {meeting.title}",
                    )
                )
                existing_titles.add(title)
    db.commit()


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _sync_deadline_reminders(db, current_user)
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(40)
    ).all()
    return [
        NotificationOut(
            id=n.id,
            meeting_id=n.meeting_id,
            kind=n.kind,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at,
        )
        for n in rows
    ]


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    db.refresh(n)
    return NotificationOut(
        id=n.id,
        meeting_id=n.meeting_id,
        kind=n.kind,
        title=n.title,
        message=n.message,
        is_read=n.is_read,
        created_at=n.created_at,
    )


@router.post("/read-all")
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.is_read == False)  # noqa: E712
        .values(is_read=True)
    )
    db.commit()
    return {"status": "ok"}
