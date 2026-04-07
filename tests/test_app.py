from datetime import UTC, date, datetime, timedelta
from importlib import reload

import pytest
from fastapi.testclient import TestClient


class FakeTwilioClient:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send_sms(self, to_number: str, body: str):
        self.sent.append({"to": to_number, "body": body})
        return type("Result", (), {"sid": f"SM{len(self.sent)}"})()


class FakeCalendarClient:
    def __init__(self, events=None, should_fail: bool = False) -> None:
        self.events = events or []
        self.should_fail = should_fail

    def list_events_for_day(self, user, target_date):
        if self.should_fail:
            raise RuntimeError("calendar down")
        return self.events


class FakeLLMClient:
    def __init__(self, outputs=None) -> None:
        self.outputs = outputs or {}
        self.prompts: list[str] = []

    def generate_structured(self, prompt, schema):
        self.prompts.append(prompt)
        queued = self.outputs.get(schema)
        if queued:
            return queued.pop(0)
        return None


@pytest.fixture()
def app_ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("JOB_AUTH_SECRET", "test-secret")
    monkeypatch.setenv("DEFAULT_TIMEZONE", "America/Los_Angeles")

    import app.core.config as config_module
    import app.db.session as session_module
    import app.api.routes as routes_module
    import app.main as main_module
    import app.schemas.llm as llm_schemas
    import app.services.briefing_service as briefing_service
    import app.services.inbound_service as inbound_service
    import app.services.review_service as review_service
    import app.services.users as users_service
    from app.clients.calendar_client import CalendarEvent

    config_module.get_settings.cache_clear()
    session_module = reload(session_module)
    routes_module = reload(routes_module)
    main_module = reload(main_module)
    fixed_today = date(2026, 4, 6)
    routes_module.today_in_timezone = lambda timezone: fixed_today
    briefing_service.today_in_timezone = lambda timezone: fixed_today
    inbound_service.today_in_timezone = lambda timezone: fixed_today
    review_service.today_in_timezone = lambda timezone: fixed_today
    users_service.get_settings.cache_clear() if hasattr(users_service, "get_settings") else None

    session_module.Base.metadata.drop_all(bind=session_module.engine)
    session_module.Base.metadata.create_all(bind=session_module.engine)

    tz = UTC
    events = [
        CalendarEvent(
            external_event_id="evt1",
            title="Dentist",
            starts_at=datetime(2026, 4, 6, 10, 0, tzinfo=tz),
            ends_at=datetime(2026, 4, 6, 11, 0, tzinfo=tz),
            is_all_day=False,
            event_date=fixed_today,
        ),
        CalendarEvent(
            external_event_id="evt2",
            title="Gym",
            starts_at=datetime(2026, 4, 6, 17, 30, tzinfo=tz),
            ends_at=datetime(2026, 4, 6, 18, 30, tzinfo=tz),
            is_all_day=False,
            event_date=fixed_today,
        ),
    ]
    fake_twilio = FakeTwilioClient()
    fake_calendar = FakeCalendarClient(events=events)
    fake_llm = FakeLLMClient(
        outputs={
            llm_schemas.MorningLLMOutput: [
                llm_schemas.MorningLLMOutput(
                    top_priorities=["finish onboarding form", "ethics outline", "book ferry"],
                    warning="You only get one serious work block before lunch.",
                )
            ],
            llm_schemas.NightReviewLLMOutput: [
                llm_schemas.NightReviewLLMOutput(
                    review_text="You did 1/3 priorities. Good: onboarding form done. Bad: ethics outline slipped again.",
                    behavior_note="You protect the easy tasks and leave the annoying one hanging.",
                    carryover_recommendation="Tomorrow's carryover: ethics outline, landlord email.",
                )
            ],
        }
    )

    main_module.app.dependency_overrides[routes_module.get_calendar_client] = lambda: fake_calendar
    main_module.app.dependency_overrides[routes_module.get_llm_client] = lambda: fake_llm
    main_module.app.dependency_overrides[routes_module.get_twilio_client] = lambda: fake_twilio

    with TestClient(main_module.app) as client:
        yield {
            "client": client,
            "session_module": session_module,
            "routes_module": routes_module,
            "fake_twilio": fake_twilio,
            "fake_calendar": fake_calendar,
            "fake_llm": fake_llm,
            "fixed_today": fixed_today,
        }

    main_module.app.dependency_overrides.clear()


def test_morning_job_persists_briefing_and_priority_state(app_ctx):
    client = app_ctx["client"]
    session_module = app_ctx["session_module"]

    client.post("/tasks", json={"text": "finish onboarding form"})
    client.post("/tasks", json={"text": "ethics outline"})
    client.post("/tasks", json={"text": "book ferry"})
    client.post("/tasks", json={"text": "send landlord email"})

    response = client.post("/jobs/morning-briefing", headers={"X-Job-Secret": "test-secret"})
    assert response.status_code == 200
    assert response.json()["messages_sent"] == 1

    with session_module.SessionLocal() as db:
        from app.models.short_term_state import ShortTermState
        from app.models.sms_message import SmsMessage, SmsMessageType

        message = db.query(SmsMessage).filter(SmsMessage.message_type == SmsMessageType.BRIEFING).one()
        assert "Calendar:" in message.body
        assert "Top 3:" in message.body
        state = db.query(ShortTermState).one()
        assert state.state_value_json["priorities"] == ["finish onboarding form", "ethics outline", "book ferry"]


def test_morning_job_degrades_when_calendar_fails(app_ctx):
    client = app_ctx["client"]
    app_ctx["fake_calendar"].should_fail = True

    client.post("/tasks", json={"text": "finish onboarding form"})
    response = client.post("/jobs/morning-briefing", headers={"X-Job-Secret": "test-secret"})
    assert response.status_code == 200

    body = app_ctx["fake_twilio"].sent[-1]["body"]
    assert "finish onboarding form" in body
    assert "Calendar:" not in body


def test_inbound_webhook_updates_task_and_handles_ambiguity(app_ctx):
    client = app_ctx["client"]
    session_module = app_ctx["session_module"]

    client.post("/tasks", json={"text": "finish slides"})
    client.post("/tasks", json={"text": "finish slide deck"})
    ambiguous = client.post(
        "/webhooks/twilio/inbound",
        data={"From": "+15555550123", "Body": "done finish", "MessageSid": "SMIN1"},
    )
    assert ambiguous.status_code == 200
    assert "multiple matches" in ambiguous.json()["reply"]

    exact = client.post(
        "/webhooks/twilio/inbound",
        data={"From": "+15555550123", "Body": "done finish slides", "MessageSid": "SMIN2"},
    )
    assert exact.status_code == 200
    assert exact.json()["reply"] == "Done: finish slides."

    with session_module.SessionLocal() as db:
        from app.models.sms_message import SmsDirection, SmsMessage
        from app.models.task import Task, TaskStatus

        inbound_count = db.query(SmsMessage).filter(SmsMessage.direction == SmsDirection.INBOUND).count()
        assert inbound_count == 2
        done_task = db.query(Task).filter(Task.text == "finish slides").one()
        assert done_task.status == TaskStatus.DONE


def test_today_and_whats_next_reply_with_remaining_tasks_and_events(app_ctx):
    client = app_ctx["client"]

    client.post("/tasks", json={"text": "finish onboarding form"})
    client.post("/tasks", json={"text": "ethics outline"})
    client.post("/jobs/morning-briefing", headers={"X-Job-Secret": "test-secret"})

    next_response = client.post("/simulate/inbound", json={"body": "what's next"})
    assert next_response.status_code == 200
    assert "Left today:" in next_response.json()["reply"]
    assert "Next event:" in next_response.json()["reply"]

    today_response = client.post("/simulate/inbound", json={"body": "today"})
    assert today_response.status_code == 200
    assert "Calendar:" in today_response.json()["reply"]
    assert "finish onboarding form" in today_response.json()["reply"]


def test_night_review_creates_carryover_and_summary(app_ctx):
    client = app_ctx["client"]
    session_module = app_ctx["session_module"]

    client.post("/tasks", json={"text": "finish onboarding form"})
    client.post("/tasks", json={"text": "ethics outline"})
    client.post("/tasks", json={"text": "send landlord email"})
    client.post("/jobs/morning-briefing", headers={"X-Job-Secret": "test-secret"})
    client.post("/simulate/inbound", json={"body": "done finish onboarding form"})
    client.post("/simulate/inbound", json={"body": "defer ethics outline"})

    response = client.post("/jobs/night-review", headers={"X-Job-Secret": "test-secret"})
    assert response.status_code == 200

    with session_module.SessionLocal() as db:
        from app.models.daily_summary import DailySummary
        from app.models.sms_message import SmsMessage, SmsMessageType
        from app.models.task import Task, TaskSource
        from app.models.user import User
        user = db.query(User).one()
        tomorrow = app_ctx["fixed_today"] + timedelta(days=1)
        carryovers = db.query(Task).filter(Task.task_date == tomorrow, Task.source == TaskSource.CARRYOVER).all()
        assert sorted(task.text for task in carryovers) == ["ethics outline", "send landlord email"]
        summary = db.query(DailySummary).one()
        assert "Good: onboarding form done" in summary.summary_text
        review = db.query(SmsMessage).filter(SmsMessage.message_type == SmsMessageType.REVIEW).one()
        assert "Pattern:" in review.body


def test_cleanup_removes_expired_records_and_job_secret_is_enforced(app_ctx):
    client = app_ctx["client"]
    session_module = app_ctx["session_module"]

    unauthorized = client.post("/jobs/cleanup")
    assert unauthorized.status_code == 401

    with session_module.SessionLocal() as db:
        from app.models.calendar_event_cache import CalendarEventCache
        from app.models.daily_summary import DailySummary
        from app.models.short_term_state import ShortTermState
        from app.models.sms_message import SmsDirection, SmsMessage, SmsMessageType
        from app.models.task import Task, TaskSource, TaskStatus
        from app.models.user import User

        user = User(phone_number="+15555550000", timezone="America/Los_Angeles")
        db.add(user)
        db.commit()
        db.refresh(user)

        old = datetime.now(UTC) - timedelta(days=8)
        new = datetime.now(UTC) - timedelta(days=2)

        db.add(SmsMessage(user_id=user.id, direction=SmsDirection.INBOUND, body="old", provider_message_id="1", message_type=SmsMessageType.FREEFORM, created_at=old))
        db.add(SmsMessage(user_id=user.id, direction=SmsDirection.INBOUND, body="new", provider_message_id="2", message_type=SmsMessageType.FREEFORM, created_at=new))
        db.add(Task(user_id=user.id, text="old task", task_date=old.date(), status=TaskStatus.PENDING, source=TaskSource.SMS, created_at=old, updated_at=old))
        db.add(Task(user_id=user.id, text="new task", task_date=new.date(), status=TaskStatus.PENDING, source=TaskSource.SMS, created_at=new, updated_at=new))
        db.add(CalendarEventCache(user_id=user.id, external_event_id="old-evt", title="Old", starts_at=old, ends_at=old, is_all_day=False, event_date=old.date(), fetched_at=old))
        db.add(CalendarEventCache(user_id=user.id, external_event_id="new-evt", title="New", starts_at=new, ends_at=new, is_all_day=False, event_date=new.date(), fetched_at=new))
        db.add(DailySummary(user_id=user.id, summary_date=old.date(), planned_count=1, completed_count=0, deferred_count=0, dropped_count=0, summary_text="old", behavior_note="old", created_at=old))
        db.add(DailySummary(user_id=user.id, summary_date=new.date(), planned_count=1, completed_count=1, deferred_count=0, dropped_count=0, summary_text="new", behavior_note="new", created_at=new))
        db.add(ShortTermState(user_id=user.id, state_key="old", state_value_json={"x": 1}, expires_at=old))
        db.add(ShortTermState(user_id=user.id, state_key="new", state_value_json={"x": 2}, expires_at=new + timedelta(days=10)))
        db.commit()

    response = client.post("/jobs/cleanup", headers={"X-Job-Secret": "test-secret"})
    assert response.status_code == 200
    assert response.json()["deleted_records"] >= 4

    with session_module.SessionLocal() as db:
        from app.models.calendar_event_cache import CalendarEventCache
        from app.models.daily_summary import DailySummary
        from app.models.short_term_state import ShortTermState
        from app.models.sms_message import SmsMessage
        from app.models.task import Task

        assert db.query(SmsMessage).filter(SmsMessage.body == "old").count() == 0
        assert db.query(SmsMessage).filter(SmsMessage.body == "new").count() == 1
        assert db.query(Task).filter(Task.text == "old task").count() == 0
        assert db.query(Task).filter(Task.text == "new task").count() == 1
        assert db.query(CalendarEventCache).filter(CalendarEventCache.title == "Old").count() == 0
        assert db.query(DailySummary).filter(DailySummary.summary_text == "old").count() == 0
        assert db.query(ShortTermState).filter(ShortTermState.state_key == "old").count() == 0
