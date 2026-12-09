from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.schemas.meeting import ActionStatus, PriorityLevel


class TaskItemOut(BaseModel):
    id: str
    meeting_id: str
    meeting_title: str
    meeting_date: Optional[str] = None
    task: str
    description: str = ""
    owner: str
    deadline: Optional[str] = None
    due_date: Optional[str] = None
    priority: PriorityLevel
    status: ActionStatus
    confirmed: bool
    is_overdue: bool = False
    completed_at: Optional[datetime] = None
    source_ref: str = ""
    source_snippet: str = ""
    confidence: float
    verified: bool
    created_at: datetime


class TaskStatsOut(BaseModel):
    total: int
    open_count: int
    in_progress_count: int
    done_count: int
    overdue_count: int
    confirmed_count: int
    completion_rate: float
