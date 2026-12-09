from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User, UserSettings, Workspace, WorkspaceMember
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    UserProfile,
    WorkspaceOut,
)
from app.services.access import get_or_create_default_workspace

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _build_user_profile(user: User) -> UserProfile:
    return UserProfile(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        organization=user.organization,
        role=user.role,
        avatar_color=user.avatar_color,
        created_at=user.created_at,
    )


def _list_user_workspaces(db: Session, user_id: str) -> list[WorkspaceOut]:
    rows = db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.created_at.asc())
    ).all()
    return [
        WorkspaceOut(
            id=ws.id,
            name=ws.name,
            description=ws.description,
            organization=ws.organization,
            owner_id=ws.owner_id,
            role=role,
            created_at=ws.created_at,
        )
        for ws, role in rows
    ]


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid email address")

    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        organization=payload.organization.strip(),
        role="admin",
    )
    db.add(user)
    db.flush()

    db.add(
        UserSettings(
            user_id=user.id,
            default_org_name=payload.organization.strip(),
        )
    )
    ws = Workspace(
        name=f"{payload.organization.strip() or payload.full_name.split()[0]} Workspace",
        description="Primary AI meeting intelligence workspace",
        organization=payload.organization.strip(),
        owner_id=user.id,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    return AuthResponse(
        access_token=token,
        user=_build_user_profile(user),
        workspaces=_list_user_workspaces(db, user.id),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    get_or_create_default_workspace(db, user)
    token = create_access_token(user.id, user.email)
    return AuthResponse(
        access_token=token,
        user=_build_user_profile(user),
        workspaces=_list_user_workspaces(db, user.id),
    )


@router.get("/me", response_model=AuthResponse)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_or_create_default_workspace(db, current_user)
    token = create_access_token(current_user.id, current_user.email)
    return AuthResponse(
        access_token=token,
        user=_build_user_profile(current_user),
        workspaces=_list_user_workspaces(db, current_user.id),
    )


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user)):
    return {"message": f"Logged out {current_user.email}"}
