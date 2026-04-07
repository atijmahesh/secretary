from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.clients.calendar_client import GoogleCalendarClient
from app.clients.openai_client import OpenAIClient
from app.clients.twilio_client import TwilioClient
from app.models.daily_summary import DailySummary
from app.models.sms_message import SmsMessageType
from app.models.task import TaskStatus
from app.models.user import User
from app.services.calendar_service import cached_events_for_day, fetch_and_cache_day_events
from app.services.formatting_service import format_night_review
from app.services.sms_service import send_and_store_sms
from app.services.state_service import get_state, priority_state_key
from app.services.task_service import carryover_tasks, compute_day_counts, list_tasks_for_day, recent_pattern_stats
from app.services.time import today_in_timezone


def send_night_review(
    db: Session,
    user: User,
    calendar_client: GoogleCalendarClient,
    llm_client: OpenAIClient,
    twilio_client: TwilioClient,
) -> str:
    today = today_in_timezone(user.timezone)
    try:
        events = fetch_and_cache_day_events(db, calendar_client, user, today)
    except Exception:
        events = cached_events_for_day(db, user.id, today)
    tasks = list_tasks_for_day(db, user.id, today)
    counts = compute_day_counts(tasks)
    priority_state = get_state(db, user.id, priority_state_key(today)) or {}
    priority_texts = priority_state.get("priorities", [])
    recent = recent_pattern_stats(db, user.id, today - timedelta(days=6), today)
    day_facts = {
        "planned_count": counts["planned"],
        "completed_count": counts["completed"],
        "deferred_count": counts["deferred"],
        "dropped_count": counts["dropped"],
        "pending_count": counts["pending"],
        "completed_tasks": [task.text for task in tasks if task.status == TaskStatus.DONE],
        "pending_tasks": [task.text for task in tasks if task.status == TaskStatus.PENDING],
        "deferred_tasks": [task.text for task in tasks if task.status == TaskStatus.DEFERRED],
        "dropped_tasks": [task.text for task in tasks if task.status == TaskStatus.DROPPED],
        "calendar_density": "busy" if len(events) >= 4 else "light",
        "carryover_candidates": [
            task.text for task in tasks if task.status == TaskStatus.DEFERRED or task.text in priority_texts and task.status == TaskStatus.PENDING
        ],
    }
    review_text, behavior_note, carryover_recommendation = format_night_review(llm_client, day_facts, recent)
    full_message = f"{review_text}\nPattern: {behavior_note}\n{carryover_recommendation}"
    summary = DailySummary(
        user_id=user.id,
        summary_date=today,
        planned_count=counts["planned"],
        completed_count=counts["completed"],
        deferred_count=counts["deferred"],
        dropped_count=counts["dropped"],
        summary_text=review_text,
        behavior_note=behavior_note,
    )
    db.add(summary)
    db.commit()
    carryover_tasks(db, user.id, today, priority_texts)
    send_and_store_sms(db, twilio_client, user, full_message, SmsMessageType.REVIEW)
    return full_message
