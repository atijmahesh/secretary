from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.calendar_event_cache import CalendarEventCache
from app.models.daily_summary import DailySummary
from app.models.sms_message import SmsMessage
from app.models.task import Task
from app.services.state_service import clear_expired_state
from app.services.time import utcnow


def run_cleanup(db: Session) -> int:
    cutoff = utcnow() - timedelta(days=7)
    deleted = 0
    deleted += db.execute(delete(SmsMessage).where(SmsMessage.created_at < cutoff)).rowcount or 0
    deleted += db.execute(delete(Task).where(Task.created_at < cutoff)).rowcount or 0
    deleted += db.execute(delete(CalendarEventCache).where(CalendarEventCache.fetched_at < cutoff)).rowcount or 0
    deleted += db.execute(delete(DailySummary).where(DailySummary.created_at < cutoff)).rowcount or 0
    deleted += clear_expired_state(db, cutoff)
    db.commit()
    return deleted
