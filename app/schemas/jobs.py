from pydantic import BaseModel


class JobResult(BaseModel):
    processed_users: int
    messages_sent: int


class CleanupResult(BaseModel):
    deleted_records: int
