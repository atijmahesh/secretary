from datetime import date, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.task import Task, TaskSource, TaskStatus


def create_task(db: Session, user_id: int, text: str, task_date: date, source: TaskSource) -> Task:
    task = Task(user_id=user_id, text=text.strip(), task_date=task_date, source=source)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def list_tasks_for_day(db: Session, user_id: int, target_date: date) -> list[Task]:
    return list(
        db.scalars(
            select(Task).where(Task.user_id == user_id, Task.task_date == target_date).order_by(Task.created_at.asc())
        ).all()
    )


def list_pending_tasks_for_day(db: Session, user_id: int, target_date: date) -> list[Task]:
    return list(
        db.scalars(
            select(Task).where(
                Task.user_id == user_id,
                Task.task_date == target_date,
                Task.status == TaskStatus.PENDING,
            )
        ).all()
    )


def find_task_for_command(db: Session, user_id: int, target_date: date, query: str) -> Task | list[Task] | None:
    normalized = query.strip().lower()
    tasks = list_pending_tasks_for_day(db, user_id, target_date)
    if not normalized:
        return None
    exact = [task for task in tasks if task.text.strip().lower() == normalized]
    if len(exact) == 1:
        return exact[0]
    partial = [task for task in tasks if normalized in task.text.strip().lower()]
    if len(partial) == 1:
        return partial[0]
    if len(exact) > 1:
        return exact
    if len(partial) > 1:
        return partial
    return None


def update_task_status(db: Session, task: Task, status: TaskStatus) -> Task:
    task.status = status
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def compute_day_counts(tasks: list[Task]) -> dict[str, int]:
    return {
        "planned": len(tasks),
        "completed": sum(1 for task in tasks if task.status == TaskStatus.DONE),
        "deferred": sum(1 for task in tasks if task.status == TaskStatus.DEFERRED),
        "dropped": sum(1 for task in tasks if task.status == TaskStatus.DROPPED),
        "pending": sum(1 for task in tasks if task.status == TaskStatus.PENDING),
    }


def recent_pattern_stats(db: Session, user_id: int, start_date: date, end_date: date) -> dict:
    tasks = list(
        db.scalars(
            select(Task).where(
                Task.user_id == user_id,
                Task.task_date >= start_date,
                Task.task_date <= end_date,
            )
        ).all()
    )
    counts = compute_day_counts(tasks)
    days = max((end_date - start_date).days + 1, 1)
    return {
        "completed": counts["completed"],
        "deferred": counts["deferred"],
        "dropped": counts["dropped"],
        "pending": counts["pending"],
        "completion_rate": round(counts["completed"] / counts["planned"], 2) if counts["planned"] else 0.0,
        "window_days": days,
    }


def carryover_tasks(db: Session, user_id: int, target_date: date, priority_texts: list[str]) -> list[Task]:
    tasks = list_tasks_for_day(db, user_id, target_date)
    next_day = target_date + timedelta(days=1)
    created: list[Task] = []
    for task in tasks:
        if task.status == TaskStatus.DEFERRED:
            created.append(create_task(db, user_id, task.text, next_day, TaskSource.CARRYOVER))
        elif task.status == TaskStatus.PENDING and task.text in priority_texts:
            created.append(create_task(db, user_id, task.text, next_day, TaskSource.CARRYOVER))
    return created
