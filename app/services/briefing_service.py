from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.clients.calendar_client import GoogleCalendarClient
from app.clients.openai_client import OpenAIClient
from app.clients.twilio_client import TwilioClient
from app.models.sms_message import SmsMessageType
from app.models.user import User
from app.services.calendar_service import fetch_and_cache_day_events
from app.services.formatting_service import choose_priorities_and_warning, format_morning_message
from app.services.sms_service import send_and_store_sms
from app.services.state_service import priority_state_key, set_state
from app.services.task_service import list_pending_tasks_for_day
from app.services.time import today_in_timezone


def _serialize_event(event) -> dict:
    return {
        "title": event.title,
        "is_all_day": event.is_all_day,
        "start_label": event.starts_at.strftime("%-I:%M") if not event.is_all_day else "",
        "end_label": event.ends_at.strftime("%-I:%M") if not event.is_all_day else "",
    }


def send_morning_briefing(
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
        events = []
    pending_tasks = list_pending_tasks_for_day(db, user.id, today)
    event_dicts = [_serialize_event(event) for event in events]
    priorities, warning = choose_priorities_and_warning(
        llm_client,
        today,
        event_dicts,
        [task.text for task in pending_tasks],
    )
    body = format_morning_message(today, event_dicts, priorities, warning)
    set_state(
        db,
        user.id,
        priority_state_key(today),
        {"priorities": priorities},
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    send_and_store_sms(db, twilio_client, user, body, SmsMessageType.BRIEFING)
    return body
