from datetime import date

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.clients.calendar_client import GoogleCalendarClient
from app.clients.openai_client import OpenAIClient
from app.clients.twilio_client import TwilioClient
from app.core.security import verify_job_secret, verify_twilio_signature
from app.db.session import get_db, init_db
from app.schemas.inbound import SimulatedInboundRequest
from app.schemas.jobs import CleanupResult, JobResult
from app.schemas.task import TaskCreate, TaskRead
from app.services.briefing_service import send_morning_briefing
from app.services.cleanup_service import run_cleanup
from app.services.inbound_service import handle_inbound_message
from app.services.review_service import send_night_review
from app.services.sms_service import send_and_store_sms
from app.services.task_service import create_task, list_tasks_for_day
from app.services.time import today_in_timezone
from app.services.users import get_or_create_default_user, list_active_users


router = APIRouter()


@router.on_event("startup")
def startup() -> None:
    init_db()


def get_calendar_client() -> GoogleCalendarClient:
    return GoogleCalendarClient()


def get_llm_client() -> OpenAIClient:
    return OpenAIClient()


def get_twilio_client() -> TwilioClient:
    return TwilioClient()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/tasks", response_model=TaskRead)
def create_task_endpoint(payload: TaskCreate, db: Session = Depends(get_db)) -> TaskRead:
    user = get_or_create_default_user(db)
    task = create_task(db, user.id, payload.text, payload.task_date or today_in_timezone(user.timezone), payload.source)
    return TaskRead.model_validate(task)


@router.get("/tasks/today", response_model=list[TaskRead])
def get_tasks_today(db: Session = Depends(get_db)) -> list[TaskRead]:
    user = get_or_create_default_user(db)
    tasks = list_tasks_for_day(db, user.id, today_in_timezone(user.timezone))
    return [TaskRead.model_validate(task) for task in tasks]


@router.post("/simulate/inbound")
def simulate_inbound(
    payload: SimulatedInboundRequest,
    db: Session = Depends(get_db),
    twilio_client: TwilioClient = Depends(get_twilio_client),
) -> dict[str, str]:
    user = get_or_create_default_user(db)
    if payload.phone_number:
        user.phone_number = payload.phone_number
        db.add(user)
        db.commit()
        db.refresh(user)
    result = handle_inbound_message(db, user, payload.body, provider_message_id=None)
    send_and_store_sms(db, twilio_client, user, result.reply_text, result.message_type)
    return {"reply": result.reply_text}


@router.post("/webhooks/twilio/inbound")
async def twilio_inbound(
    request: Request,
    db: Session = Depends(get_db),
    twilio_client: TwilioClient = Depends(get_twilio_client),
    x_twilio_signature: str | None = Header(default=None),
) -> JSONResponse:
    form = await request.form()
    verify_twilio_signature(str(request.url), {str(k): str(v) for k, v in form.items()}, x_twilio_signature)
    user = get_or_create_default_user(db)
    inbound_number = str(form.get("From") or "")
    if inbound_number and user.phone_number != inbound_number:
        user.phone_number = inbound_number
        db.add(user)
        db.commit()
        db.refresh(user)
    result = handle_inbound_message(db, user, str(form.get("Body") or ""), provider_message_id=str(form.get("MessageSid") or ""))
    send_and_store_sms(db, twilio_client, user, result.reply_text, result.message_type)
    return JSONResponse({"reply": result.reply_text})


@router.post("/jobs/morning-briefing", response_model=JobResult, dependencies=[Depends(verify_job_secret)])
def morning_job(
    db: Session = Depends(get_db),
    calendar_client: GoogleCalendarClient = Depends(get_calendar_client),
    llm_client: OpenAIClient = Depends(get_llm_client),
    twilio_client: TwilioClient = Depends(get_twilio_client),
) -> JobResult:
    users = list_active_users(db) or [get_or_create_default_user(db)]
    messages_sent = 0
    for user in users:
        send_morning_briefing(db, user, calendar_client, llm_client, twilio_client)
        messages_sent += 1
    return JobResult(processed_users=len(users), messages_sent=messages_sent)


@router.post("/jobs/night-review", response_model=JobResult, dependencies=[Depends(verify_job_secret)])
def night_job(
    db: Session = Depends(get_db),
    calendar_client: GoogleCalendarClient = Depends(get_calendar_client),
    llm_client: OpenAIClient = Depends(get_llm_client),
    twilio_client: TwilioClient = Depends(get_twilio_client),
) -> JobResult:
    users = list_active_users(db) or [get_or_create_default_user(db)]
    messages_sent = 0
    for user in users:
        send_night_review(db, user, calendar_client, llm_client, twilio_client)
        messages_sent += 1
    return JobResult(processed_users=len(users), messages_sent=messages_sent)


@router.post("/jobs/cleanup", response_model=CleanupResult, dependencies=[Depends(verify_job_secret)])
def cleanup_job(db: Session = Depends(get_db)) -> CleanupResult:
    deleted = run_cleanup(db)
    return CleanupResult(deleted_records=deleted)
