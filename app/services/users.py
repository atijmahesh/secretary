from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import User


def get_or_create_default_user(db: Session) -> User:
    user = db.scalar(select(User).where(User.is_active.is_(True)).limit(1))
    if user:
        return user
    settings = get_settings()
    user = User(phone_number="+10000000000", timezone=settings.default_timezone)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def list_active_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).where(User.is_active.is_(True))).all())
