from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


def now_in_timezone(timezone: str) -> datetime:
    return datetime.now(ZoneInfo(timezone))


def today_in_timezone(timezone: str) -> date:
    return now_in_timezone(timezone).date()


def utcnow() -> datetime:
    return datetime.now(UTC)
