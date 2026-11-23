from django.db import transaction

from apps.core.exceptions import AIGenerationFailed
from apps.core.translations import default_translation
from services.ai.generator import GenerationError, generate
from services.ai.schemas import QuestionType, StoryOut
from services.bible.reference_format import normalize_reference

from .models import Question, Story


def _story_checks(payload: dict):
    """Cross-checks between the request and the model's answer."""

    def check(out: StoryOut) -> list[str]:
        problems = []
        if out.age_group != payload["age_group"]:
            problems.append(f"age_group '{out.age_group}' != requested '{payload['age_group']}'")
        if normalize_reference(out.bible_reference).lower() != payload["bible_reference"].lower():
            problems.append(
                f"bible_reference '{out.bible_reference}' != requested "
                f"'{payload['bible_reference']}'"
            )
        answerable = [q for q in out.questions if q.type != QuestionType.DISCUSSION]
        discussion = [q for q in out.questions if q.type == QuestionType.DISCUSSION]
        output_type = payload["output_type"]
        if output_type == Story.OutputType.STORY_ONLY and out.questions:
            problems.append("story_only output must not include questions")
        if output_type != Story.OutputType.STORY_ONLY and not answerable:
            problems.append("expected at least one comprehension question")
        if output_type == Story.OutputType.FULL_LESSON and not discussion:
            problems.append("full_lesson output needs discussion questions")
        return problems

    return check


def generate_story(*, user, data: dict) -> Story:
    age_group = data["age_group"]
    payload = {
        "bible_reference": data["bible_reference"],
        "age_group": age_group.code,
        "reading_level": data.get("reading_level") or age_group.default_reading_level,
        "translation": data.get("translation") or default_translation(),
        "output_type": data["output_type"],
    }
    try:
        out, ai_request = generate(
            user=user, task="story", payload=payload, schema=StoryOut, checks=_story_checks(payload)
        )
    except GenerationError as err:
        raise AIGenerationFailed(err.message, err.ai_request.pk) from err

    with transaction.atomic():
        story = Story.objects.create(
            owner=user,
            ai_request=ai_request,
            title=out.title,
            bible_reference=payload["bible_reference"],
            translation=payload["translation"],
            age_group=age_group,
            reading_level=payload["reading_level"],
            output_type=payload["output_type"],
            story_text=out.story,
            moral_lesson=out.moral_lesson,
            memory_verse_reference=out.memory_verse_reference,
        )
        Question.objects.bulk_create(
            Question(
                story=story,
                question_type=q.type.value,
                prompt=q.prompt,
                options=q.options,
                answer=q.answer,
                order=i,
            )
            for i, q in enumerate(out.questions, start=1)
        )
    return story
