"""Deterministic fake providers.

`FakeProvider` returns valid, schema-conforming JSON so the API can be built
and tested without a real model (used in CI). The two broken variants return
invalid output on purpose so error handling can be tested end to end.
"""

import json
import re
from itertools import cycle, islice
from typing import Any

from services.bible.references import parse_reference

from .base import AIProvider, ProviderResponse

CURATED_STORIES = [
    ("God Creates the World", "Genesis 1"),
    ("Noah and the Ark", "Genesis 6"),
    ("Abraham Trusts God", "Genesis 12"),
    ("Joseph Forgives His Brothers", "Genesis 45"),
    ("Baby Moses in the Basket", "Exodus 2"),
    ("Crossing the Red Sea", "Exodus 14"),
    ("David and Goliath", "1 Samuel 17"),
    ("Daniel in the Lions' Den", "Daniel 6"),
    ("Jonah and the Big Fish", "Jonah 1"),
    ("Jesus Is Born", "Luke 2"),
    ("The Good Samaritan", "Luke 10"),
    ("The Lost Son Comes Home", "Luke 15"),
]

WORKSHEET_TITLES = {
    "fill_in_blanks": ("Fill in the Blanks", "Write the missing word on each line."),
    "match_following": ("Match It Up", "Draw a line from each item to its match."),
    "multiple_choice": ("Choose the Answer", "Circle the best answer for each question."),
    "true_false": ("True or False", "Circle True or False for each sentence."),
    "word_search": ("Word Search", "Find and circle each word from the story."),
    "verse_tracing": ("Trace the Memory Verse", "Trace the verse carefully, then say it."),
    "handwriting": ("Handwriting Practice", "Copy each sentence neatly on the lines."),
    "coloring": ("Color the Story", "Color the picture and talk about the story."),
}

STORY_MORAL = "We can trust God and be brave, because He is always with us."


def _distractors(reference: str) -> list[str]:
    pool = ["Genesis 50", "Exodus 3", "Revelation 22"]
    return [ref for ref in pool if ref.lower() != reference.lower()][:2]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _longest_word(sentence: str) -> str | None:
    words = [w for w in re.findall(r"[A-Za-z]+", sentence) if len(w) >= 4]
    return max(words, key=len) if words else None


class FakeProvider(AIProvider):
    name = "fake"
    model = "fake-deterministic-v1"

    def generate(self, task: str, payload: dict[str, Any]) -> ProviderResponse:
        builders = {
            "story": self._story,
            "worksheet": self._worksheet,
            "reading_plan": self._reading_plan,
        }
        if task not in builders:
            raise ValueError(f"Unsupported task: {task}")
        return ProviderResponse(text=json.dumps(builders[task](payload)), model=self.model)

    # --- tasks -----------------------------------------------------------
    def _story(self, p: dict[str, Any]) -> dict[str, Any]:
        ref = p["bible_reference"]
        output_type = p["output_type"]
        story = (
            f"This is a {p['reading_level']} story for children aged {p['age_group']}, "
            f"retold from {ref}. God's people faced a hard day, but they chose to trust God. "
            "They prayed, they were brave, and they were kind to others. "
            "God was with them and kept His promises. "
            "At the end of the day, everyone saw that God is faithful."
        )
        questions: list[dict[str, Any]] = []
        if output_type in {"story_and_questions", "full_lesson"}:
            questions += [
                {
                    "type": "mcq",
                    "prompt": "Which Bible passage is this story from?",
                    "options": [ref, *_distractors(ref)],
                    "answer": ref,
                },
                {
                    "type": "true_false",
                    "prompt": "God's people chose to trust God.",
                    "options": [],
                    "answer": "True",
                },
                {
                    "type": "short_answer",
                    "prompt": "What did God's people do when they faced a hard day?",
                    "options": [],
                    "answer": "They prayed and trusted God.",
                },
            ]
        if output_type == "full_lesson":
            questions += [
                {"type": "discussion", "prompt": "When is it hard for you to be brave?"},
                {"type": "discussion", "prompt": "How can you show kindness this week?"},
            ]
        return {
            "title": f"A Children's Story from {ref}",
            "age_group": p["age_group"],
            "bible_reference": ref,
            "story": story,
            "moral_lesson": STORY_MORAL,
            "memory_verse_reference": parse_reference(ref).first_verse().canonical,
            "questions": questions,
        }

    def _worksheet(self, p: dict[str, Any]) -> dict[str, Any]:
        kind = p["worksheet_type"]
        s = p["story"]
        title, instructions = WORKSHEET_TITLES[kind]
        ref = s["bible_reference"]

        if kind == "fill_in_blanks":
            items = []
            for sentence in _sentences(s["story"])[:4]:
                word = _longest_word(sentence)
                if word:
                    items.append({"sentence": sentence.replace(word, "_____", 1), "answer": word})
        elif kind == "match_following":
            items = [
                {"left": "Bible passage", "right": ref},
                {"left": "Story title", "right": s["title"]},
                {"left": "Memory verse", "right": s["memory_verse_reference"]},
                {"left": "Lesson", "right": "Trust God and be brave"},
            ]
        elif kind == "multiple_choice":
            items = [
                {"prompt": q["prompt"], "options": q["options"], "answer": q["answer"]}
                for q in s["questions"]
                if q["type"] == "mcq"
            ] or [
                {
                    "prompt": "Which Bible passage is this story from?",
                    "options": [ref, *_distractors(ref)],
                    "answer": ref,
                }
            ]
        elif kind == "true_false":
            items = [
                {"statement": "God's people chose to trust God.", "answer": "True"},
                {"statement": f"This story comes from {_distractors(ref)[0]}.", "answer": "False"},
            ]
        elif kind == "word_search":
            words = sorted(
                {w.upper() for w in re.findall(r"[A-Za-z]+", s["story"]) if len(w) >= 4},
                key=lambda w: (-len(w), w),
            )[:8]
            items = [{"word": w} for w in words]
        elif kind == "verse_tracing":
            # Verse text is filled from the Bible database (Phase 3), never by the model.
            items = [{"reference": s["memory_verse_reference"], "text": ""}]
        elif kind == "handwriting":
            items = [{"text": s["title"]}, {"text": s["moral_lesson"]}]
        else:  # coloring
            items = [{"scene": f"A picture of {s['title']}", "caption": s["moral_lesson"]}]

        return {"title": f"{title}: {s['title']}", "instructions": instructions, "items": items}

    def _reading_plan(self, p: dict[str, Any]) -> dict[str, Any]:
        days = int(p["days"])
        theme = p["theme"]
        picks = islice(cycle(CURATED_STORIES), days)
        return {
            "title": p.get("title") or f"{theme}: a {days}-day reading plan",
            "days": [
                {
                    "day_number": i,
                    "bible_reference": ref,
                    "title": story_title,
                    "focus": f"Read {ref} together and talk about {theme.lower()}.",
                }
                for i, (story_title, ref) in enumerate(picks, start=1)
            ],
        }


class FakeBadReferenceProvider(FakeProvider):
    """Valid JSON and schema, but cites Bible references that do not exist."""

    name = "fake_bad_reference"

    def _story(self, p: dict[str, Any]) -> dict[str, Any]:
        return {**super()._story(p), "memory_verse_reference": "Daniel 13:1"}

    def _worksheet(self, p: dict[str, Any]) -> dict[str, Any]:
        out = super()._worksheet(p)
        if p["worksheet_type"] == "verse_tracing":
            out["items"] = [{"reference": "Daniel 13:1", "text": "Invented scripture."}]
        return out

    def _reading_plan(self, p: dict[str, Any]) -> dict[str, Any]:
        out = super()._reading_plan(p)
        out["days"][0]["bible_reference"] = "Jude 2:1"
        return out


class FakeInvalidJsonProvider(AIProvider):
    """Returns text that is not JSON (simulates a model ignoring the format)."""

    name = "fake_invalid_json"

    def generate(self, task: str, payload: dict[str, Any]) -> ProviderResponse:
        return ProviderResponse(text="Sure! Here is your story: {not json", model="fake-broken")


class FakeSchemaViolationProvider(AIProvider):
    """Returns JSON that does not match the schema (missing/empty fields)."""

    name = "fake_schema_violation"

    def generate(self, task: str, payload: dict[str, Any]) -> ProviderResponse:
        return ProviderResponse(text=json.dumps({"title": "", "extra": 1}), model="fake-broken")
