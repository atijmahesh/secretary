# Secretary

SMS-first personal secretary MVP built with FastAPI, SQLAlchemy, Postgres-ready models, Twilio webhooks, Google Calendar integration, and OpenAI-assisted message formatting.

## What it does

- Sends a morning briefing with today's date, calendar, top priorities, and one warning
- Accepts inbound SMS commands to update tasks and ask what's next
- Sends a nightly accountability review grounded in computed facts
- Keeps only a rolling 7-day memory window for short-term data

## Stack

- FastAPI
- SQLAlchemy + Alembic
- Postgres in production, SQLite-friendly for local tests
- Twilio for SMS
- Google Calendar API
- OpenAI Responses API

## Quickstart

1. Create a virtualenv and install dependencies.
2. Copy `.env.example` to `.env` and fill in credentials.
3. Run migrations.
4. Start the API with `uvicorn app.main:app --reload`.

## Environment

See `.env.example` for the expected settings. Important values:

- `DATABASE_URL`
- `OPENAI_API_KEY`
- `TWILIO_ACCOUNT_SID`
- `TWILIO_AUTH_TOKEN`
- `TWILIO_PHONE_NUMBER`
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `JOB_AUTH_SECRET`

## Endpoints

- `GET /health`
- `POST /webhooks/twilio/inbound`
- `POST /jobs/morning-briefing`
- `POST /jobs/night-review`
- `POST /jobs/cleanup`
- `POST /tasks`
- `GET /tasks/today`
- `POST /simulate/inbound`

## Tests

Run:

```bash
pytest
```
