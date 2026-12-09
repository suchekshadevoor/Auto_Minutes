from pydantic import BaseModel


class TimelinePoint(BaseModel):
    label: str
    meetings: int
    hours: float
    action_items: int


class TopicCount(BaseModel):
    topic: str
    count: int


class AnalyticsOverviewOut(BaseModel):
    total_meetings: int
    completed_meetings: int
    processing_meetings: int
    total_hours_processed: float
    action_items_generated: int
    pending_tasks: int
    in_progress_tasks: int
    completed_tasks: int
    overdue_tasks: int
    decisions_count: int
    unresolved_issues_count: int
    meetings_over_time: list[TimelinePoint]
    top_topics: list[TopicCount]
    recurring_issues: list[TopicCount]
    meeting_types_breakdown: list[TopicCount]
