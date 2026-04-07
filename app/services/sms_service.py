from app.clients.twilio_client import TwilioClient
from app.models.sms_message import SmsDirection, SmsMessageType
from app.models.user import User
from app.services.message_service import store_message


def send_and_store_sms(db, twilio_client: TwilioClient, user: User, body: str, message_type: SmsMessageType) -> None:
    result = twilio_client.send_sms(user.phone_number, body)
    store_message(
        db,
        user_id=user.id,
        direction=SmsDirection.OUTBOUND,
        body=body,
        provider_message_id=result.sid,
        message_type=message_type,
    )
