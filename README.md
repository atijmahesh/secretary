# Secretary

SMS-first personal secretary MVP built with FastAPI, SQLAlchemy, Postgres, Twilio webhooks, Google Calendar integration, and OpenAI-assisted message formatting.

## What it does

- Sends a morning briefing with today's date, calendar, top priorities, and one warning
- Accepts inbound SMS commands to update tasks and ask what's next
- Sends a nightly accountability review grounded in computed facts
- Keeps only a rolling 7-day memory window for short-term data

## Stack

- FastAPI
- SQLAlchemy + Alembic
- Postgres locally and in production
- Twilio for SMS
- Google Calendar API
- OpenAI Responses API

## Quickstart

1. Start Postgres with Docker Compose.
2. Create a virtualenv and install dependencies.
3. Copy `.env.example` to `.env` and fill in credentials.
4. Run migrations.
5. Start the API with `uvicorn app.main:app --reload`.

### Local Postgres

Start the database:

```bash
docker compose up -d db
```

The default local connection string is:

```bash
postgresql+psycopg://secretary:secretary@127.0.0.1:5432/secretary
```

Check that Postgres is up:

```bash
docker compose ps
```

Run migrations:

```bash
alembic upgrade head
```

Start the API:

```bash
uvicorn app.main:app --reload
```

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
python3 -m pytest
```
