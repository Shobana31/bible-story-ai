"""Phase 4 'done when': validated stories for 10 reference passages across 3 age groups,
plus every worksheet type and a reading plan, from the real local model.

Pass/fail is only about validity (JSON, schema, references, checks). Quality
numbers (length, sentence fit) are recorded in the report for Phase 8 evals.
"""

import time

import pytest

from tests.ai_eval.conftest import record, sentence_lengths
from tests.api.helpers import WORKSHEET_TYPES
from tests.contracts import StoryContract, WorksheetContract, check

pytestmark = [pytest.mark.ai_eval, pytest.mark.slow]

REFERENCE_STORIES = [
    ("Genesis 1", "3-5", "story_only"),
    ("Genesis 6", "3-5", "story_and_questions"),
    ("Exodus 2", "3-5", "story_and_questions"),
    ("1 Samuel 17", "6-8", "story_and_questions"),
    ("Daniel 6", "6-8", "full_lesson"),
    ("Jonah 1", "6-8", "story_and_questions"),
    ("Luke 2:1-20", "6-8", "full_lesson"),
    ("Exodus 14", "9-12", "story_and_questions"),
    ("Luke 15:11-32", "9-12", "full_lesson"),
    ("Ruth 1", "9-12", "story_and_questions"),
]
MAX_WORDS = {"3-5": 8, "6-8": 12, "9-12": 18}


def _audit(client, ai_id):
    return client.get(f"/api/ai-requests/{ai_id}/").json()


@pytest.mark.parametrize(
    "reference, age_group, output_type",
    REFERENCE_STORIES,
    ids=[f"{r}|{a}|{o}" for r, a, o in REFERENCE_STORIES],
)
def test_reference_story(real_ai, auth_api, reference, age_group, output_type):
    start = time.perf_counter()
    response = auth_api.post(
        "/api/stories/generate/",
        json={
            "bible_reference": reference,
            "age_group": age_group,
            "output_type": output_type,
            "translation": "BSB",
        },
        timeout=900,
    )
    seconds = time.perf_counter() - start
    body = response.json()
    ai_id = body.get("ai_request") or body.get("ai_request_id")
    audit = _audit(auth_api, ai_id) if ai_id else {}
    case = f"story {reference} {age_group} {output_type}"

    if response.status_code != 201:
        record(
            case=case,
            ok=False,
            seconds=seconds,
            attempts=audit.get("attempts"),
            error=audit.get("error_message") or response.text,
        )
        pytest.fail(f"{case}: {response.status_code} {audit.get('error_message')}")

    story = check(StoryContract, body)
    lengths = sentence_lengths(story.story_text)
    limit = MAX_WORDS[age_group]
    record(
        case=case,
        ok=True,
        seconds=round(seconds, 1),
        attempts=audit["attempts"],
        prompt_tokens=audit["prompt_tokens"],
        output_tokens=audit["output_tokens"],
        title=story.title,
        words=len(story.story_text.split()),
        longest_sentence=max(lengths),
        sentence_fit_pct=round(100 * sum(n <= limit for n in lengths) / len(lengths)),
        questions=len(story.questions),
        activities=len(story.activities),
        memory_verse=story.memory_verse_reference,
        repair_errors=[a["error"] for a in audit["attempt_log"]],
    )
    assert story.bible_reference == reference
    assert story.memory_verse_text, "memory verse text comes from the Bible DB"
    if output_type == "full_lesson":
        assert story.activities and story.lesson_plan


@pytest.mark.parametrize("worksheet_type", WORKSHEET_TYPES)
def test_worksheet_types(real_ai, auth_api, worksheet_type, settings):
    # Each test gets a fresh database, so make the story with the fake provider (fast),
    # then generate the worksheet with the real model.
    settings.AI_PROVIDER = "fake"
    story = auth_api.post(
        "/api/stories/generate/",
        json={
            "bible_reference": "Daniel 6",
            "age_group": "6-8",
            "translation": "BSB",
            "output_type": "full_lesson",
        },
    ).json()
    settings.AI_PROVIDER = "ollama"

    start = time.perf_counter()
    response = auth_api.post(
        "/api/worksheets/generate/",
        json={"story": story["id"], "worksheet_type": worksheet_type},
        timeout=900,
    )
    seconds = time.perf_counter() - start
    body = response.json()
    ai_id = body.get("ai_request") or body.get("ai_request_id")
    audit = _audit(auth_api, ai_id)
    case = f"worksheet {worksheet_type}"
    record(
        case=case,
        ok=response.status_code == 201,
        seconds=round(seconds, 1),
        attempts=audit["attempts"],
        items=len(body.get("content", [])),
        error=audit["error_message"],
    )

    assert response.status_code == 201, audit["error_message"]
    worksheet = check(WorksheetContract, body)
    pdf = auth_api.post(f"/api/worksheets/{worksheet.id}/pdf/")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_reading_plan(real_ai, auth_api):
    start = time.perf_counter()
    response = auth_api.post(
        "/api/reading-plans/",
        json={"theme": "Courage", "age_group": "6-8", "days": 7},
        timeout=900,
    )
    seconds = time.perf_counter() - start
    body = response.json()
    ai_id = body.get("ai_request") or body.get("ai_request_id")
    audit = _audit(auth_api, ai_id)
    record(
        case="reading plan Courage 7 days",
        ok=response.status_code == 201,
        seconds=round(seconds, 1),
        attempts=audit["attempts"],
        days=[d["bible_reference"] for d in body.get("days", [])],
        error=audit["error_message"],
    )

    assert response.status_code == 201, audit["error_message"]
    assert [d["day_number"] for d in body["days"]] == list(range(1, 8))
