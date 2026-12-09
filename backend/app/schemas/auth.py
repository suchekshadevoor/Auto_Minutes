from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    organization: str = Field(default="", max_length=160)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserProfile(BaseModel):
    id: str
    full_name: str
    email: str
    organization: str
    role: str
    avatar_color: str
    created_at: datetime


class WorkspaceOut(BaseModel):
    id: str
    name: str
    description: str
    organization: str
    owner_id: str
    role: str = "owner"
    created_at: datetime


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    organization: str = Field(default="", max_length=160)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfile
    workspaces: list[WorkspaceOut] = Field(default_factory=list)
