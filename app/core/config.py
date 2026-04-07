from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Secretary"
    environment: str = "development"
    database_url: str = "sqlite:///./secretary.db"
    default_timezone: str = "America/Los_Angeles"
    openai_api_key: str = ""
    openai_model: str = "gpt-5-mini"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""
    job_auth_secret: str = ""
    exclude_declined_events: bool = True
    max_sms_length: int = Field(default=700, ge=160, le=1600)


@lru_cache
def get_settings() -> Settings:
    return Settings()
