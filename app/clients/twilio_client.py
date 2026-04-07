from dataclasses import dataclass

from twilio.rest import Client

from app.core.config import get_settings


@dataclass
class SmsSendResult:
    sid: str | None


class TwilioClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None
        if self.settings.twilio_account_sid and self.settings.twilio_auth_token:
            self._client = Client(self.settings.twilio_account_sid, self.settings.twilio_auth_token)

    def send_sms(self, to_number: str, body: str) -> SmsSendResult:
        if not self._client or not self.settings.twilio_phone_number:
            return SmsSendResult(sid=None)
        message = self._client.messages.create(
            from_=self.settings.twilio_phone_number,
            to=to_number,
            body=body,
        )
        return SmsSendResult(sid=message.sid)
