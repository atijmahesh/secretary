from datetime import date, datetime

from app.clients.openai_client import OpenAIClient
from app.core.config import get_settings
from app.schemas.llm import MorningLLMOutput, NightReviewLLMOutput


def clamp_sms(body: str) -> str:
    max_length = get_settings().max_sms_length
    if len(body) <= max_length:
        return body
    return body[: max_length - 3].rstrip() + "..."


def build_morning_prompt(target_date: date, events: list[dict], tasks: list[str], recent_context: dict | None) -> str:
    return (
        "You format a concise SMS morning briefing.\n"
        "Rules: no fluff, no invented facts, no therapy language, keep it sharp.\n"
        f"Date: {target_date.isoformat()}\n"
        f"Events: {events}\n"
        f"Pending tasks: {tasks}\n"
        f"Recent context: {recent_context or {}}\n"
        "Return top_priorities and one warning."
    )


def build_night_prompt(day_facts: dict, recent_patterns: dict) -> str:
    return (
        "You format a concise SMS accountability review.\n"
        "Rules: blunt but useful, no invented facts, no cringe, no fake certainty.\n"
        f"Day facts: {day_facts}\n"
        f"Recent patterns: {recent_patterns}\n"
        "Return review_text, behavior_note, and carryover_recommendation."
    )


def choose_priorities_and_warning(
    llm_client: OpenAIClient,
    target_date: date,
    event_dicts: list[dict],
    pending_tasks: list[str],
    recent_context: dict | None = None,
) -> tuple[list[str], str]:
    if len(pending_tasks) <= 3:
        default_warning = "Keep the first real open block for the hardest task."
        return pending_tasks, default_warning
    prompt = build_morning_prompt(target_date, event_dicts, pending_tasks, recent_context)
    output = llm_client.generate_structured(prompt, MorningLLMOutput)
    if output:
        priorities = output.top_priorities[:3] if output.top_priorities else pending_tasks[:3]
        return priorities, output.warning
    return pending_tasks[:3], "Your list is longer than your day. Finish the hard thing first."


def format_morning_message(target_date: date, events: list[dict], priorities: list[str], warning: str) -> str:
    header = target_date.strftime("%a %b %-d")
    all_day = [event["title"] for event in events if event["is_all_day"]]
    timed = [event for event in events if not event["is_all_day"]]
    lines = [header]
    if events:
        lines.append("Calendar:")
        if all_day:
            for title in all_day:
                lines.append(f"All day {title}")
        for event in timed:
            lines.append(f"{event['start_label']}-{event['end_label']} {event['title']}")
    if priorities:
        lines.append("Top 3:")
        for idx, task in enumerate(priorities, start=1):
            lines.append(f"{idx}) {task}")
    lines.append(f"Watchout: {warning}")
    return clamp_sms("\n".join(lines))


def format_night_review(
    llm_client: OpenAIClient,
    day_facts: dict,
    recent_patterns: dict,
) -> tuple[str, str, str]:
    prompt = build_night_prompt(day_facts, recent_patterns)
    output = llm_client.generate_structured(prompt, NightReviewLLMOutput)
    if output:
        return clamp_sms(output.review_text), output.behavior_note, output.carryover_recommendation
    completed = ", ".join(day_facts["completed_tasks"]) or "nothing meaningful"
    missed = ", ".join(day_facts["pending_tasks"]) or "none"
    review = (
        f"You did {day_facts['completed_count']}/{day_facts['planned_count']} planned tasks. "
        f"Done: {completed}. Missed or delayed: {missed}."
    )
    behavior = "You handle the easy wins first when the annoying task is still sitting there."
    carryover = f"Tomorrow's carryover: {', '.join(day_facts['carryover_candidates']) or 'nothing'}."
    return clamp_sms(review), behavior, carryover
