"""Deterministic fake providers.

`FakeProvider` returns valid, schema-conforming JSON so the API can be built
and tested without a real model (used in CI). The two broken variants return
invalid output on purpose so error handling can be tested end to end.
"""

import json
import re
from itertools import cycle, islice
from typing import Any

from services.ai.prompting import Prompt, story_words
from services.bible.curated import CURATED_STORIES
from services.bible.references import parse_reference

from .base import AIProvider, ProviderResponse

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

STORY_FILLER = [
    "Morning came, and the people remembered how God had helped them before.",
    "They talked to God and asked Him to show them what to do next.",
    "Their friends watched and wondered why they were not afraid.",
    "Little by little, everyone could see that God was keeping them safe.",
    "When the hard day was over, they sang and thanked God together.",
]

STORY_MORAL = "We can trust God and be brave, because He is always with us."


def _distractors(reference: str) -> list[str]:
    pool = ["Genesis 50", "Exodus 3", "Revelation 22"]
    return [ref for ref in pool if ref.lower() != reference.lower()][:2]


def _lesson_extras(ref: str) -> dict[str, Any]:
    return {
        "activities": [
            {
                "kind": "game",
                "title": "Brave Steps",
                "instructions": "Children step forward each time they name a way to be brave.",
                "materials": [],
                "minutes": 10,
            },
            {
                "kind": "craft",
                "title": "Prayer Hands",
                "instructions": "Trace hands on paper; write a prayer on each finger.",
                "materials": ["paper", "crayons"],
                "minutes": 15,
            },
        ],
        "lesson_plan": {
            "objective": f"Children will learn from {ref} that they can trust God.",
            "steps": [
                {
                    "title": "Welcome",
                    "minutes": 5,
                    "description": "Greet the children and sing a song.",
                },
                {
                    "title": "Story time",
                    "minutes": 10,
                    "description": f"Read the story from {ref} together.",
                },
                {
                    "title": "Questions",
                    "minutes": 10,
                    "description": "Ask the comprehension questions.",
                },
                {
                    "title": "Activity",
                    "minutes": 15,
                    "description": "Play Brave Steps or make Prayer Hands.",
                },
                {
                    "title": "Closing prayer",
                    "minutes": 5,
                    "description": "Thank God for always being with us.",
                },
            ],
        },
    }


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _longest_word(sentence: str) -> str | None:
    words = [w for w in re.findall(r"[A-Za-z]+", sentence) if len(w) >= 4]
    return max(words, key=len) if words else None


class FakeProvider(AIProvider):
    name = "fake"
    model = "fake-deterministic-v1"

    def generate(self, prompt: Prompt) -> ProviderResponse:
        if prompt.task == "story_text":
            return ProviderResponse(text=self._story_text(prompt.payload), model=self.model)
        builders = {
            "story": self._story,
            "worksheet": self._worksheet,
            "reading_plan": self._reading_plan,
        }
        if prompt.task not in builders:
            raise ValueError(f"Unsupported task: {prompt.task}")
        text = json.dumps(builders[prompt.task](prompt.payload))
        return ProviderResponse(text=text, model=self.model)

    # --- tasks -----------------------------------------------------------
    def _story_text(self, p: dict[str, Any]) -> str:
        ref = p["bible_reference"]
        paragraphs = [
            f"This is a {p['reading_level']} story for children aged {p['age_group']}, "
            f"retold from {ref}. God's people faced a hard day, but they chose to trust God. "
            "They prayed, they were brave, and they were kind to others. "
            "God was with them and kept His promises. "
            "At the end of the day, everyone saw that God is faithful."
        ]
        filler = cycle(STORY_FILLER)
        while len(" ".join(paragraphs).split()) < story_words(p["age_group"])[0]:
            paragraphs.append(next(filler))
        return "\n\n".join(paragraphs)

    def _story(self, p: dict[str, Any]) -> dict[str, Any]:
        ref = p["bible_reference"]
        output_type = p["output_type"]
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
            "moral_lesson": STORY_MORAL,
            "memory_verse_reference": parse_reference(ref).first_verse().canonical,
            "questions": questions,
            **(_lesson_extras(ref) if output_type == "full_lesson" else {}),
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


class FakeInvalidJsonProvider(FakeProvider):
    """Returns text that is not JSON (simulates a model ignoring the format).

    Plain-text steps (the story text) still succeed, so the JSON step is what fails.
    """

    name = "fake_invalid_json"

    def generate(self, prompt: Prompt) -> ProviderResponse:
        if prompt.schema is None:
            return super().generate(prompt)
        return ProviderResponse(text="Sure! Here is your story: {not json", model="fake-broken")


class FakeSchemaViolationProvider(FakeProvider):
    """Returns JSON that does not match the schema (missing/empty fields)."""

    name = "fake_schema_violation"

    def generate(self, prompt: Prompt) -> ProviderResponse:
        if prompt.schema is None:
            return super().generate(prompt)
        return ProviderResponse(text=json.dumps({"title": "", "extra": 1}), model="fake-broken")


class FakeRepairableProvider(FakeProvider):
    """Broken JSON on the first attempt, a valid answer when asked to repair it."""

    name = "fake_repairable"

    def generate(self, prompt: Prompt) -> ProviderResponse:
        if prompt.schema is not None and not prompt.is_repair:
            return ProviderResponse(text='```json\n{"title": "Oops",', model=self.model)
        return super().generate(prompt)
