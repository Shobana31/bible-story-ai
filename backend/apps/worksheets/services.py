from apps.core.exceptions import AIGenerationFailed, BibleTextUnavailable
from apps.stories.models import Story
from services.ai.generator import GenerationError, generate
from services.ai.schemas import WORKSHEET_SCHEMAS, WorksheetOut
from services.bible.passages import Passage, PassageUnavailable, get_passage
from services.bible.references import InvalidReference, parse_reference

from .models import Worksheet


def _story_payload(story: Story) -> dict:
    return {
        "title": story.title,
        "bible_reference": story.bible_reference,
        "age_group": story.age_group.code,
        "story": story.story_text,
        "moral_lesson": story.moral_lesson,
        "memory_verse_reference": story.memory_verse_reference,
        "questions": [
            {
                "type": q.question_type,
                "prompt": q.prompt,
                "options": q.options,
                "answer": q.answer,
            }
            for q in story.questions.all()
        ],
    }


def _tracing_checks(passage: Passage):
    """Verse-tracing items must cite real verses from the story's passage."""

    def check(out: WorksheetOut) -> list[str]:
        problems = []
        for n, item in enumerate(out.items, start=1):
            try:
                ref = parse_reference(item.reference)
            except InvalidReference as err:
                problems.append(f"item {n}: reference '{item.reference}' is invalid: {err}")
                continue
            if not passage.reference.contains(ref):
                problems.append(f"item {n}: {ref} is not inside {passage.reference}")
        return problems

    return check


def _with_scripture(items: list[dict], passage: Passage) -> list[dict]:
    """Replace any verse text in the model's items with the text from the database."""
    return [
        {
            **item,
            "reference": (ref := parse_reference(item["reference"])).canonical,
            "text": passage.subset(ref).text,
        }
        for item in items
    ]


def generate_worksheet(*, user, data: dict) -> Worksheet:
    story: Story = data["story"]
    kind = data["worksheet_type"]
    passage = None
    if kind == Worksheet.WorksheetType.VERSE_TRACING:
        try:
            passage = get_passage(story.bible_reference, story.translation)
        except PassageUnavailable as err:
            raise BibleTextUnavailable(str(err)) from err

    payload = {"worksheet_type": kind, "story": _story_payload(story)}
    try:
        out, ai_request = generate(
            user=user,
            task="worksheet",
            payload=payload,
            schema=WORKSHEET_SCHEMAS[kind],
            checks=_tracing_checks(passage) if passage else None,
        )
    except GenerationError as err:
        raise AIGenerationFailed(err.message, err.ai_request.pk) from err

    items = [item.model_dump(mode="json") for item in out.items]
    if passage:
        items = _with_scripture(items, passage)

    return Worksheet.objects.create(
        owner=user,
        story=story,
        ai_request=ai_request,
        worksheet_type=data["worksheet_type"],
        title=out.title,
        instructions=out.instructions,
        content=items,
        include_answer_key=data["include_answer_key"],
    )
