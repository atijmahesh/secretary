from sqlalchemy.orm import Session

from app.models.sms_message import SmsDirection, SmsMessage, SmsMessageType


def store_message(
    db: Session,
    user_id: int,
    direction: SmsDirection,
    body: str,
    provider_message_id: str | None,
    message_type: SmsMessageType,
) -> SmsMessage:
    message = SmsMessage(
        user_id=user_id,
        direction=direction,
        body=body,
        provider_message_id=provider_message_id,
        message_type=message_type,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return message
