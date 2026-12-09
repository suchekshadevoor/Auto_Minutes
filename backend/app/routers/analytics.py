from collections import Counter, defaultdict
from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.meeting import Meeting
from app.models.user import User
from app.schemas.analytics import AnalyticsOverviewOut, TimelinePoint, TopicCount
from app.services.access import get_user_workspace_ids

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverviewOut)
def get_analytics_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws_ids = get_user_workspace_ids(db, current_user.id)
    stmt = select(Meeting).where(Meeting.archived == False)  # noqa: E712
    if ws_ids:
        stmt = stmt.where((Meeting.workspace_id.in_(ws_ids)) | (Meeting.user_id == current_user.id))
    else:
        stmt = stmt.where(Meeting.user_id == current_user.id)

    meetings = list(db.scalars(stmt.order_by(Meeting.created_at.asc())).all())
    today = date.today()

    total_meetings = len(meetings)
    completed_meetings = sum(1 for m in meetings if m.status == "completed")
    processing_meetings = sum(1 for m in meetings if m.status in {"queued", "processing"})
    total_hours = round(sum(m.duration_seconds or 0.0 for m in meetings) / 3600.0, 2)

    all_actions = [a for m in meetings for a in m.action_items]
    pending_tasks = sum(1 for a in all_actions if a.status == "open")
    in_progress_tasks = sum(1 for a in all_actions if a.status == "in_progress")
    completed_tasks = sum(1 for a in all_actions if a.status == "done")

    overdue_tasks = 0
    for a in all_actions:
        if a.status != "done" and a.due_date:
            try:
                if date.fromisoformat(a.due_date[:10]) < today:
                    overdue_tasks += 1
            except ValueError:
                pass

    decisions_count = sum(len(m.decisions) for m in meetings)
    unresolved_issues_count = sum(
        sum(1 for q in m.open_questions if not q.resolved)
        + sum(1 for r in m.risks if not r.mitigated)
        for m in meetings
    )

    timeline_buckets: dict[str, dict] = defaultdict(lambda: {"meetings": 0, "hours": 0.0, "action_items": 0})
    topic_counter: Counter[str] = Counter()
    issue_counter: Counter[str] = Counter()
    type_counter: Counter[str] = Counter()

    for m in meetings:
        label = (m.meeting_date or m.created_at.strftime("%Y-%m-%d"))[:7]
        timeline_buckets[label]["meetings"] += 1
        timeline_buckets[label]["hours"] += round((m.duration_seconds or 0.0) / 3600.0, 2)
        timeline_buckets[label]["action_items"] += len(m.action_items)

        type_counter[m.meeting_type or "General"] += 1
        for t in m.key_topics or []:
            name = (t.get("topic") or "").strip()
            if name:
                topic_counter[name] += 1
        for q in m.open_questions:
            if not q.resolved:
                issue_counter[q.text[:60]] += 1
        for r in m.risks:
            if not r.mitigated:
                issue_counter[r.text[:60]] += 1

    meetings_over_time = [
        TimelinePoint(
            label=k,
            meetings=v["meetings"],
            hours=round(v["hours"], 2),
            action_items=v["action_items"],
        )
        for k, v in sorted(timeline_buckets.items())
    ]

    return AnalyticsOverviewOut(
        total_meetings=total_meetings,
        completed_meetings=completed_meetings,
        processing_meetings=processing_meetings,
        total_hours_processed=total_hours,
        action_items_generated=len(all_actions),
        pending_tasks=pending_tasks,
        in_progress_tasks=in_progress_tasks,
        completed_tasks=completed_tasks,
        overdue_tasks=overdue_tasks,
        decisions_count=decisions_count,
        unresolved_issues_count=unresolved_issues_count,
        meetings_over_time=meetings_over_time,
        top_topics=[TopicCount(topic=k, count=v) for k, v in topic_counter.most_common(8)],
        recurring_issues=[TopicCount(topic=k, count=v) for k, v in issue_counter.most_common(6)],
        meeting_types_breakdown=[TopicCount(topic=k, count=v) for k, v in type_counter.most_common(6)],
    )
