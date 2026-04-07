from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.sms_message import SmsDirection, SmsMessageType
from app.models.task import TaskSource, TaskStatus
from app.models.user import User
from app.services.calendar_service import cached_events_for_day, fetch_and_cache_day_events
from app.services.message_service import store_message
from app.services.task_service import create_task, find_task_for_command, list_pending_tasks_for_day, update_task_status
from app.services.time import today_in_timezone


@dataclass
class InboundResult:
    reply_text: str
    message_type: SmsMessageType = SmsMessageType.REPLY


def _format_next_event(event) -> str:
    if not event:
        return "No more calendar events."
    if getattr(event, "is_all_day", False):
        return f"Next event: all day {event.title}."
    return f"Next event: {event.starts_at.strftime('%-I:%M')} {event.title}."


def _format_pending_tasks(tasks) -> str:
    if not tasks:
        return "No pending tasks left today."
    return "Left today: " + "; ".join(task.text for task in tasks[:5]) + "."


def _ambiguous_reply(matches: list) -> str:
    options = ", ".join(match.text for match in matches[:3])
    return f"Be specific. I found multiple matches: {options}."


def handle_inbound_message(
    db: Session,
    user: User,
    body: str,
    provider_message_id: str | None,
) -> InboundResult:
    today = today_in_timezone(user.timezone)
    cleaned = body.strip()
    lowered = cleaned.lower()

    store_message(
        db,
        user_id=user.id,
        direction=SmsDirection.INBOUND,
        body=cleaned,
        provider_message_id=provider_message_id,
        message_type=SmsMessageType.FREEFORM,
    )

    if lowered.startswith("add task "):
        task_text = cleaned[9:].strip()
        if not task_text:
            return InboundResult("Send `add task <task>`.")
        create_task(db, user.id, task_text, today, TaskSource.SMS)
        return InboundResult(f"Added: {task_text}.")

    if lowered in {"what's next", "what’s next"}:
        tasks = list_pending_tasks_for_day(db, user.id, today)
        events = cached_events_for_day(db, user.id, today)
        next_event = next((event for event in events if not event.is_all_day), None)
        reply = f"{_format_pending_tasks(tasks)} {_format_next_event(next_event)}"
        return InboundResult(reply)

    if lowered == "today":
        tasks = list_pending_tasks_for_day(db, user.id, today)
        events = cached_events_for_day(db, user.id, today)
        if not events:
            reply = f"{_format_pending_tasks(tasks)} No calendar events cached today."
        else:
            event_text = "; ".join(
                (
                    f"all day {event.title}"
                    if event.is_all_day
                    else f"{event.starts_at.strftime('%-I:%M')}-{event.ends_at.strftime('%-I:%M')} {event.title}"
                )
                for event in events[:5]
            )
            reply = f"Calendar: {event_text}. {_format_pending_tasks(tasks)}"
        return InboundResult(reply)

    if lowered == "help":
        return InboundResult("Commands: done <task>, add task <task>, defer <task>, drop <task>, what's next, today.")

    for prefix, status, verb in (
        ("done ", TaskStatus.DONE, "Done"),
        ("defer ", TaskStatus.DEFERRED, "Deferred"),
        ("drop ", TaskStatus.DROPPED, "Dropped"),
    ):
        if lowered.startswith(prefix):
            query = cleaned[len(prefix) :].strip()
            match = find_task_for_command(db, user.id, today, query)
            if match is None:
                return InboundResult("I couldn't find that task for today.")
            if isinstance(match, list):
                return InboundResult(_ambiguous_reply(match))
            update_task_status(db, match, status)
            return InboundResult(f"{verb}: {match.text}.")

    return InboundResult("I didn't parse that. Use: done, add task, defer, drop, what's next, today, help.")
