from django.db import transaction

from apps.core.exceptions import AIGenerationFailed, BibleTextUnavailable
from services.ai.generator import GenerationError, generate
from services.ai.schemas import QuestionType, StoryOut
from services.bible.passages import Passage, PassageUnavailable, resolve_passage
from services.bible.references import InvalidReference, parse_reference

from .models import Question, Story

MAX_MEMORY_VERSE_VERSES = 3


def _story_checks(payload: dict, passage: Passage):
    """Cross-checks between the request, the Bible database and the model's answer."""

    def check(out: StoryOut) -> list[str]:
        problems = []
        if out.age_group != payload["age_group"]:
            problems.append(f"age_group '{out.age_group}' != requested '{payload['age_group']}'")

        try:
            returned = parse_reference(out.bible_reference).canonical
        except InvalidReference as err:
            problems.append(f"bible_reference '{out.bible_reference}' is invalid: {err}")
        else:
            if returned != payload["bible_reference"]:
                problems.append(
                    f"bible_reference '{returned}' != requested '{payload['bible_reference']}'"
                )

        try:
            memory = parse_reference(out.memory_verse_reference)
        except InvalidReference as err:
            problems.append(
                f"memory_verse_reference '{out.memory_verse_reference}' is invalid: {err}"
            )
        else:
            if not passage.reference.contains(memory):
                problems.append(f"memory verse {memory} is not inside {passage.reference}")
            elif memory.verse_count > MAX_MEMORY_VERSE_VERSES:
                problems.append(
                    f"memory verse {memory} is {memory.verse_count} verses "
                    f"(max {MAX_MEMORY_VERSE_VERSES})"
                )
            elif not passage.subset(memory).text:
                problems.append(f"memory verse {memory} has no text in {passage.translation}")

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
    try:
        passage = resolve_passage(data["bible_reference"], data.get("translation"))
    except PassageUnavailable as err:
        raise BibleTextUnavailable(str(err)) from err

    payload = {
        "bible_reference": passage.reference.canonical,
        "age_group": age_group.code,
        "reading_level": data.get("reading_level") or age_group.default_reading_level,
        "translation": passage.translation,
        "output_type": data["output_type"],
        "passage_text": passage.text,
    }
    try:
        out, ai_request = generate(
            user=user,
            task="story",
            payload=payload,
            schema=StoryOut,
            checks=_story_checks(payload, passage),
        )
    except GenerationError as err:
        raise AIGenerationFailed(err.message, err.ai_request.pk) from err

    # Scripture comes from the database, never from the model.
    memory = parse_reference(out.memory_verse_reference)
    with transaction.atomic():
        story = Story.objects.create(
            owner=user,
            ai_request=ai_request,
            title=out.title,
            bible_reference=passage.reference.canonical,
            translation=passage.translation,
            requested_translation=passage.requested_translation,
            age_group=age_group,
            reading_level=payload["reading_level"],
            output_type=payload["output_type"],
            story_text=out.story,
            moral_lesson=out.moral_lesson,
            memory_verse_reference=memory.canonical,
            memory_verse_text=passage.subset(memory).text,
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
