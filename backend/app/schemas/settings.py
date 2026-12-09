from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class UserSettingsOut(BaseModel):
    theme: str
    default_language: str
    email_notifications: bool
    in_app_notifications: bool
    deadline_reminders: bool
    default_summary_length: str
    default_org_name: str
    retain_raw_files: bool


class UserSettingsUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    organization: Optional[str] = Field(default=None, max_length=160)
    theme: Optional[str] = Field(default=None, pattern="^(dark|light)$")
    default_language: Optional[str] = Field(default=None, max_length=32)
    email_notifications: Optional[bool] = None
    in_app_notifications: Optional[bool] = None
    deadline_reminders: Optional[bool] = None
    default_summary_length: Optional[str] = Field(default=None, pattern="^(concise|standard|detailed)$")
    default_org_name: Optional[str] = Field(default=None, max_length=160)
    retain_raw_files: Optional[bool] = None


class StorageInfoOut(BaseModel):
    total_files: int
    total_outputs: int
    uploads_bytes: int
    outputs_bytes: int
    total_bytes: int


class NotificationOut(BaseModel):
    id: str
    meeting_id: Optional[str] = None
    kind: str
    title: str
    message: str
    is_read: bool
    created_at: datetime
