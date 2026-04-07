from datetime import date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.short_term_state import ShortTermState


def set_state(db: Session, user_id: int, key: str, value: dict, expires_at: datetime) -> None:
    existing = db.scalar(select(ShortTermState).where(ShortTermState.user_id == user_id, ShortTermState.state_key == key))
    if existing:
        existing.state_value_json = value
        existing.expires_at = expires_at
        db.add(existing)
    else:
        db.add(ShortTermState(user_id=user_id, state_key=key, state_value_json=value, expires_at=expires_at))
    db.commit()


def get_state(db: Session, user_id: int, key: str) -> dict | None:
    state = db.scalar(select(ShortTermState).where(ShortTermState.user_id == user_id, ShortTermState.state_key == key))
    if not state:
        return None
    return state.state_value_json


def priority_state_key(target_date: date) -> str:
    return f"top_priorities:{target_date.isoformat()}"


def clear_expired_state(db: Session, cutoff: datetime) -> int:
    result = db.execute(delete(ShortTermState).where(ShortTermState.expires_at < cutoff))
    db.commit()
    return result.rowcount or 0
