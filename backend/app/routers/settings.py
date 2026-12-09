from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.meeting import Meeting
from app.models.user import User, UserSettings, Workspace
from app.schemas.settings import StorageInfoOut, UserSettingsOut, UserSettingsUpdate
from app.services.access import get_user_workspace_ids
from app.services.storage import safe_delete_path

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _ensure_settings(db: Session, user: User) -> UserSettings:
    if user.settings:
        return user.settings
    s = UserSettings(user_id=user.id, default_org_name=user.organization)
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.get("", response_model=UserSettingsOut)
def get_settings_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = _ensure_settings(db, current_user)
    return UserSettingsOut(
        theme=s.theme,
        default_language=s.default_language,
        email_notifications=s.email_notifications,
        in_app_notifications=s.in_app_notifications,
        deadline_reminders=s.deadline_reminders,
        default_summary_length=s.default_summary_length,
        default_org_name=s.default_org_name,
        retain_raw_files=s.retain_raw_files,
    )


@router.patch("", response_model=UserSettingsOut)
def update_settings_endpoint(
    payload: UserSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = _ensure_settings(db, current_user)
    data = payload.model_dump(exclude_unset=True)
    if "full_name" in data:
        current_user.full_name = data.pop("full_name").strip()
    if "organization" in data:
        current_user.organization = data.pop("organization").strip()
    for k, v in data.items():
        setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return UserSettingsOut(
        theme=s.theme,
        default_language=s.default_language,
        email_notifications=s.email_notifications,
        in_app_notifications=s.in_app_notifications,
        deadline_reminders=s.deadline_reminders,
        default_summary_length=s.default_summary_length,
        default_org_name=s.default_org_name,
        retain_raw_files=s.retain_raw_files,
    )


@router.get("/storage", response_model=StorageInfoOut)
def get_storage_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws_ids = get_user_workspace_ids(db, current_user.id)
    stmt = select(Meeting)
    if ws_ids:
        stmt = stmt.where((Meeting.workspace_id.in_(ws_ids)) | (Meeting.user_id == current_user.id))
    else:
        stmt = stmt.where(Meeting.user_id == current_user.id)

    meetings = list(db.scalars(stmt).all())
    total_files = 0
    total_outputs = 0
    uploads_bytes = 0
    outputs_bytes = 0
    for m in meetings:
        total_files += len(m.files)
        total_outputs += len(m.outputs)
        uploads_bytes += sum(f.size_bytes for f in m.files)
        outputs_bytes += sum(o.size_bytes for o in m.outputs)

    return StorageInfoOut(
        total_files=total_files,
        total_outputs=total_outputs,
        uploads_bytes=uploads_bytes,
        outputs_bytes=outputs_bytes,
        total_bytes=uploads_bytes + outputs_bytes,
    )


@router.delete("/account", status_code=204)
def delete_account_and_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meetings = list(db.scalars(select(Meeting).where(Meeting.user_id == current_user.id)).all())
    for m in meetings:
        for f in m.files:
            safe_delete_path(f.storage_path)
        for o in m.outputs:
            safe_delete_path(o.file_path)
        db.delete(m)

    owned_ws = list(db.scalars(select(Workspace).where(Workspace.owner_id == current_user.id)).all())
    for ws in owned_ws:
        db.delete(ws)

    db.delete(current_user)
    db.commit()
