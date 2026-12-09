from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.meeting import Meeting
from app.models.user import User, Workspace, WorkspaceMember


def get_user_workspace_ids(db: Session, user_id: str) -> list[str]:
    """Return all workspace IDs the user is a member of."""
    rows = db.scalars(
        select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == user_id)
    ).all()
    return list(rows)


def get_or_create_default_workspace(db: Session, user: User) -> Workspace:
    """Return user's first workspace or create a personal workspace if none exists."""
    membership = db.scalar(
        select(WorkspaceMember)
        .where(WorkspaceMember.user_id == user.id)
        .order_by(WorkspaceMember.joined_at.asc())
    )
    if membership:
        ws = db.get(Workspace, membership.workspace_id)
        if ws:
            return ws

    ws = Workspace(
        name=f"{user.full_name.split()[0]}'s Workspace",
        description="Default meeting intelligence workspace",
        organization=user.organization or "Personal",
        owner_id=user.id,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.commit()
    db.refresh(ws)
    return ws


def verify_workspace_access(db: Session, workspace_id: str, user_id: str) -> Workspace:
    """Verify user belongs to the specified workspace."""
    member = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this workspace",
        )
    ws = db.get(Workspace, workspace_id)
    if not ws:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    return ws


def verify_meeting_access(db: Session, meeting_id: str, user: User) -> Meeting:
    """Fetch meeting and enforce workspace/user ownership authorization."""
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found")

    ws_ids = get_user_workspace_ids(db, user.id)
    if meeting.workspace_id and meeting.workspace_id in ws_ids:
        return meeting
    if meeting.user_id == user.id:
        return meeting

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have access to this meeting",
    )
