from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.task import TaskSource, TaskStatus


class TaskCreate(BaseModel):
    text: str = Field(min_length=1, max_length=280)
    task_date: date | None = None
    source: TaskSource = TaskSource.SEEDED


class TaskRead(BaseModel):
    id: int
    text: str
    task_date: date
    status: TaskStatus
    source: TaskSource
    created_at: datetime

    model_config = {"from_attributes": True}
