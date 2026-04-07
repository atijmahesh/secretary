from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.clients.calendar_client import CalendarEvent, GoogleCalendarClient
from app.models.calendar_event_cache import CalendarEventCache
from app.models.user import User


def fetch_and_cache_day_events(
    db: Session,
    calendar_client: GoogleCalendarClient,
    user: User,
    target_date: date,
) -> list[CalendarEvent]:
    events = calendar_client.list_events_for_day(user, target_date)
    db.execute(
        delete(CalendarEventCache).where(
            CalendarEventCache.user_id == user.id,
            CalendarEventCache.event_date == target_date,
        )
    )
    for event in events:
        db.add(
            CalendarEventCache(
                user_id=user.id,
                external_event_id=event.external_event_id,
                title=event.title,
                starts_at=event.starts_at,
                ends_at=event.ends_at,
                is_all_day=event.is_all_day,
                event_date=event.event_date,
            )
        )
    db.commit()
    return events


def cached_events_for_day(db: Session, user_id: int, target_date: date) -> list[CalendarEventCache]:
    return list(
        db.scalars(
            select(CalendarEventCache).where(
                CalendarEventCache.user_id == user_id,
                CalendarEventCache.event_date == target_date,
            )
        ).all()
    )
