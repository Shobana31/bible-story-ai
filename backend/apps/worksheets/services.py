from apps.core.exceptions import AIGenerationFailed
from apps.stories.models import Story
from services.ai.generator import GenerationError, generate
from services.ai.schemas import WorksheetOut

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


def generate_worksheet(*, user, data: dict) -> Worksheet:
    story: Story = data["story"]
    payload = {"worksheet_type": data["worksheet_type"], "story": _story_payload(story)}
    try:
        out, ai_request = generate(
            user=user, task="worksheet", payload=payload, schema=WorksheetOut
        )
    except GenerationError as err:
        raise AIGenerationFailed(err.message, err.ai_request.pk) from err

    return Worksheet.objects.create(
        owner=user,
        story=story,
        ai_request=ai_request,
        worksheet_type=data["worksheet_type"],
        title=out.title,
        instructions=out.instructions,
        content=out.items,
        include_answer_key=data["include_answer_key"],
    )
