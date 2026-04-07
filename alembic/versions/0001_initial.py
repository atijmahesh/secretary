"""initial secretary schema"""

from alembic import op
import sqlalchemy as sa


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("phone_number", sa.String(length=32), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("morning_send_time", sa.Time(), nullable=False),
        sa.Column("night_send_time", sa.Time(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("google_refresh_token", sa.String(length=2048), nullable=True),
        sa.Column("google_calendar_id", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_phone_number", "users", ["phone_number"], unique=True)
    op.create_index("ix_users_is_active", "users", ["is_active"], unique=False)

    task_status = sa.Enum("pending", "done", "deferred", "dropped", name="taskstatus")
    task_source = sa.Enum("seeded", "sms", "carryover", "system", name="tasksource")
    sms_direction = sa.Enum("inbound", "outbound", name="smsdirection")
    sms_type = sa.Enum("briefing", "review", "reply", "freeform", name="smsmessagetype")
    task_status.create(op.get_bind(), checkfirst=True)
    task_source.create(op.get_bind(), checkfirst=True)
    sms_direction.create(op.get_bind(), checkfirst=True)
    sms_type.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("task_date", sa.Date(), nullable=False),
        sa.Column("status", task_status, nullable=False),
        sa.Column("source", task_source, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tasks_user_id", "tasks", ["user_id"], unique=False)
    op.create_index("ix_tasks_task_date", "tasks", ["task_date"], unique=False)
    op.create_index("ix_tasks_status", "tasks", ["status"], unique=False)

    op.create_table(
        "sms_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("direction", sms_direction, nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("message_type", sms_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sms_messages_user_id", "sms_messages", ["user_id"], unique=False)
    op.create_index("ix_sms_messages_provider_message_id", "sms_messages", ["provider_message_id"], unique=False)
    op.create_index("ix_sms_messages_message_type", "sms_messages", ["message_type"], unique=False)
    op.create_index("ix_sms_messages_created_at", "sms_messages", ["created_at"], unique=False)

    op.create_table(
        "calendar_events_cache",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("external_event_id", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_all_day", sa.Boolean(), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_calendar_events_cache_user_id", "calendar_events_cache", ["user_id"], unique=False)
    op.create_index("ix_calendar_events_cache_external_event_id", "calendar_events_cache", ["external_event_id"], unique=False)
    op.create_index("ix_calendar_events_cache_event_date", "calendar_events_cache", ["event_date"], unique=False)

    op.create_table(
        "daily_summaries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("summary_date", sa.Date(), nullable=False),
        sa.Column("planned_count", sa.Integer(), nullable=False),
        sa.Column("completed_count", sa.Integer(), nullable=False),
        sa.Column("deferred_count", sa.Integer(), nullable=False),
        sa.Column("dropped_count", sa.Integer(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("behavior_note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_daily_summaries_user_id", "daily_summaries", ["user_id"], unique=False)
    op.create_index("ix_daily_summaries_summary_date", "daily_summaries", ["summary_date"], unique=False)

    op.create_table(
        "short_term_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("state_key", sa.String(length=255), nullable=False),
        sa.Column("state_value_json", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_short_term_state_user_id", "short_term_state", ["user_id"], unique=False)
    op.create_index("ix_short_term_state_state_key", "short_term_state", ["state_key"], unique=False)
    op.create_index("ix_short_term_state_expires_at", "short_term_state", ["expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_short_term_state_expires_at", table_name="short_term_state")
    op.drop_index("ix_short_term_state_state_key", table_name="short_term_state")
    op.drop_index("ix_short_term_state_user_id", table_name="short_term_state")
    op.drop_table("short_term_state")

    op.drop_index("ix_daily_summaries_summary_date", table_name="daily_summaries")
    op.drop_index("ix_daily_summaries_user_id", table_name="daily_summaries")
    op.drop_table("daily_summaries")

    op.drop_index("ix_calendar_events_cache_event_date", table_name="calendar_events_cache")
    op.drop_index("ix_calendar_events_cache_external_event_id", table_name="calendar_events_cache")
    op.drop_index("ix_calendar_events_cache_user_id", table_name="calendar_events_cache")
    op.drop_table("calendar_events_cache")

    op.drop_index("ix_sms_messages_created_at", table_name="sms_messages")
    op.drop_index("ix_sms_messages_message_type", table_name="sms_messages")
    op.drop_index("ix_sms_messages_provider_message_id", table_name="sms_messages")
    op.drop_index("ix_sms_messages_user_id", table_name="sms_messages")
    op.drop_table("sms_messages")

    op.drop_index("ix_tasks_status", table_name="tasks")
    op.drop_index("ix_tasks_task_date", table_name="tasks")
    op.drop_index("ix_tasks_user_id", table_name="tasks")
    op.drop_table("tasks")

    op.drop_index("ix_users_is_active", table_name="users")
    op.drop_index("ix_users_phone_number", table_name="users")
    op.drop_table("users")

    sa.Enum(name="smsmessagetype").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="smsdirection").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="tasksource").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="taskstatus").drop(op.get_bind(), checkfirst=True)
