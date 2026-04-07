from fastapi import Header, HTTPException, status
from twilio.request_validator import RequestValidator

from app.core.config import get_settings


def verify_job_secret(x_job_secret: str | None = Header(default=None)) -> None:
    settings = get_settings()
    if not settings.job_auth_secret:
        return
    if x_job_secret != settings.job_auth_secret:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid job secret")


def verify_twilio_signature(url: str, form_data: dict[str, str], x_twilio_signature: str | None) -> None:
    settings = get_settings()
    if not settings.twilio_auth_token:
        return
    if not x_twilio_signature:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Twilio signature")
    validator = RequestValidator(settings.twilio_auth_token)
    if not validator.validate(url, form_data, x_twilio_signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Twilio signature")
