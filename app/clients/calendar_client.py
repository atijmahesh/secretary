from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from app.core.config import get_settings
from app.models.user import User


@dataclass
class CalendarEvent:
    external_event_id: str
    title: str
    starts_at: datetime
    ends_at: datetime
    is_all_day: bool
    event_date: date


class GoogleCalendarClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    def list_events_for_day(self, user: User, target_date: date) -> list[CalendarEvent]:
        if not user.google_refresh_token:
            return []
        tz = ZoneInfo(user.timezone)
        start = datetime.combine(target_date, time.min, tzinfo=tz)
        end = start + timedelta(days=1)
        creds = Credentials(
            token=None,
            refresh_token=user.google_refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=self.settings.google_client_id,
            client_secret=self.settings.google_client_secret,
            scopes=["https://www.googleapis.com/auth/calendar.readonly"],
        )
        service = build("calendar", "v3", credentials=creds, cache_discovery=False)
        response = (
            service.events()
            .list(
                calendarId=user.google_calendar_id,
                timeMin=start.astimezone(UTC).isoformat(),
                timeMax=end.astimezone(UTC).isoformat(),
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        items = []
        for item in response.get("items", []):
            if self.settings.exclude_declined_events:
                attendees = item.get("attendees", [])
                if any(att.get("self") and att.get("responseStatus") == "declined" for att in attendees):
                    continue
            start_data = item.get("start", {})
            end_data = item.get("end", {})
            is_all_day = "date" in start_data
            if is_all_day:
                starts_at = datetime.fromisoformat(f"{start_data['date']}T00:00:00").replace(tzinfo=tz)
                ends_at = datetime.fromisoformat(f"{end_data['date']}T00:00:00").replace(tzinfo=tz)
            else:
                starts_at = datetime.fromisoformat(start_data["dateTime"]).astimezone(tz)
                ends_at = datetime.fromisoformat(end_data["dateTime"]).astimezone(tz)
            items.append(
                CalendarEvent(
                    external_event_id=item["id"],
                    title=item.get("summary", "Untitled"),
                    starts_at=starts_at,
                    ends_at=ends_at,
                    is_all_day=is_all_day,
                    event_date=target_date,
                )
            )
        return items
