from datetime import datetime, time

from sqlalchemy import Boolean, DateTime, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    phone_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    timezone: Mapped[str] = mapped_column(String(64), default="America/Los_Angeles")
    morning_send_time: Mapped[time] = mapped_column(Time(), default=time(8, 0))
    night_send_time: Mapped[time] = mapped_column(Time(), default=time(21, 30))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    google_refresh_token: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    google_calendar_id: Mapped[str] = mapped_column(String(255), default="primary")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
