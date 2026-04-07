from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SmsDirection(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class SmsMessageType(StrEnum):
    BRIEFING = "briefing"
    REVIEW = "review"
    REPLY = "reply"
    FREEFORM = "freeform"


class SmsMessage(Base):
    __tablename__ = "sms_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    direction: Mapped[SmsDirection] = mapped_column(Enum(SmsDirection), index=True)
    body: Mapped[str] = mapped_column(Text())
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    message_type: Mapped[SmsMessageType] = mapped_column(Enum(SmsMessageType), default=SmsMessageType.FREEFORM, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, index=True)
