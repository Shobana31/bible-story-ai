from django.db import transaction

from apps.core.exceptions import AIGenerationFailed
from apps.core.translations import default_translation
from services.ai.generator import GenerationError, generate
from services.ai.schemas import ReadingPlanOut
from services.bible.passages import MAX_PASSAGE_VERSES
from services.bible.references import InvalidReference, parse_reference

from .models import ReadingPlan, ReadingPlanDay


def _plan_checks(requested_days: int):
    def check(out: ReadingPlanOut) -> list[str]:
        numbers = [d.day_number for d in out.days]
        problems = []
        if len(out.days) != requested_days:
            problems.append(f"expected {requested_days} days, got {len(out.days)}")
        if numbers != list(range(1, len(numbers) + 1)):
            problems.append("day numbers must run 1..N in order")
        for day in out.days:
            try:
                ref = parse_reference(day.bible_reference)
            except InvalidReference as err:
                problems.append(f"day {day.day_number}: '{day.bible_reference}' is invalid: {err}")
                continue
            if ref.verse_count > MAX_PASSAGE_VERSES:
                problems.append(
                    f"day {day.day_number}: {ref} is {ref.verse_count} verses "
                    f"(max {MAX_PASSAGE_VERSES})"
                )
        return problems

    return check


def generate_reading_plan(*, user, data: dict) -> ReadingPlan:
    age_group = data["age_group"]
    payload = {
        "theme": data["theme"],
        "age_group": age_group.code,
        "age_label": age_group.label,
        "age_guidance": age_group.guidance,
        "days": data["days"],
        "title": data.get("title") or "",
        "translation": data.get("translation") or default_translation(),
    }
    try:
        out, ai_request = generate(
            user=user,
            task="reading_plan",
            payload=payload,
            schema=ReadingPlanOut,
            checks=_plan_checks(data["days"]),
        )
    except GenerationError as err:
        raise AIGenerationFailed(err.message, err.ai_request.pk) from err

    with transaction.atomic():
        plan = ReadingPlan.objects.create(
            owner=user,
            ai_request=ai_request,
            title=payload["title"] or out.title,
            theme=payload["theme"],
            age_group=age_group,
            translation=payload["translation"],
            start_date=data.get("start_date"),
        )
        ReadingPlanDay.objects.bulk_create(
            ReadingPlanDay(
                plan=plan,
                day_number=day.day_number,
                bible_reference=parse_reference(day.bible_reference).canonical,
                title=day.title,
                focus=day.focus,
            )
            for day in out.days
        )
    return plan
