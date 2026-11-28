"""One ReportLab builder per worksheet type.

A builder turns a worksheet's items into flowables for the worksheet pages and,
for types that have answers, the answer-key pages. Items can be edited by users,
so every builder tolerates missing keys and wrong types instead of crashing.
All user and AI text is escaped before it reaches ReportLab's mini-markup.
"""

import json
import random
import re
from dataclasses import dataclass
from string import ascii_lowercase, ascii_uppercase
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .flowables import ColoringFrame, OutlinedText, blank_rows, guide_rows
from .theme import BOLD, GUIDE, MUTED, SCRIPTURE_BG, SCRIPTURE_EDGE, SHADE, Theme
from .word_search import (
    EAST,
    NORTH,
    NORTH_EAST,
    NORTH_WEST,
    SOUTH,
    SOUTH_EAST,
    SOUTH_WEST,
    WEST,
    build_word_search,
)

Items = list[dict[str, Any]]


@dataclass(frozen=True)
class Context:
    theme: Theme
    age_group: str
    width: float  # usable frame width
    height: float  # usable frame height
    seed: str  # stable per worksheet + content: shuffles and grids repeat exactly


def text(item: Any, key: str) -> str:
    value = item.get(key, "") if isinstance(item, dict) else ""
    return "" if value is None else str(value)


def para(value: Any, style) -> Paragraph:
    return Paragraph(escape(str(value)), style)


class Builder:
    has_answer_key = False
    EMPTY = "This worksheet has no items yet."

    def __init__(self, items: Items, ctx: Context):
        self.items = [item if isinstance(item, dict) else {"value": item} for item in items]
        self.ctx = ctx
        self.theme = ctx.theme
        self.rng = random.Random(f"{ctx.seed}:{type(self).__name__}")

    def body(self) -> list[Flowable]:
        raise NotImplementedError

    def answers(self) -> list[Flowable]:
        return []

    def numbered_answers(self, answers: list[str]) -> list[Flowable]:
        return [para(f"{n}. {answer}", self.theme.body) for n, answer in enumerate(answers, 1)]

    def gap(self, factor: float = 0.8) -> Spacer:
        return Spacer(1, self.theme.body_size * factor)


class FillInBlanks(Builder):
    has_answer_key = True
    BLANK = "_" * 12

    def body(self):
        out: list[Flowable] = []
        answers = [a for a in (text(i, "answer") for i in self.items) if a]
        if answers:
            bank = answers[:]
            self.rng.shuffle(bank)
            box = Table(
                [
                    [para("Word bank", self.theme.heading)],
                    [para(" \u00a0\u00a0•\u00a0\u00a0 ".join(bank), self.theme.body)],
                ],
                colWidths=[self.ctx.width],
            )
            box.setStyle(
                TableStyle(
                    [
                        ("BOX", (0, 0), (-1, -1), 1, GUIDE),
                        ("LEFTPADDING", (0, 0), (-1, -1), 10),
                        ("BOTTOMPADDING", (0, -1), (-1, -1), 10),
                    ]
                )
            )
            out += [box, self.gap(1.2)]
        for n, item in enumerate(self.items, 1):
            sentence = re.sub(r"_{3,}", self.BLANK, text(item, "sentence"))
            out += [para(f"{n}. {sentence}", self.theme.body), self.gap()]
        return out

    def answers(self):
        return self.numbered_answers([text(i, "answer") for i in self.items])


class MatchFollowing(Builder):
    has_answer_key = True

    def __init__(self, items, ctx):
        super().__init__(items, ctx)
        self.order = self._derangement(len(self.items))

    def _derangement(self, n: int) -> list[int]:
        """Shuffled right-hand column where no answer sits next to its own question."""
        order = list(range(n))
        if n < 2:
            return order
        for _ in range(100):
            self.rng.shuffle(order)
            if all(i != j for i, j in enumerate(order)):
                return order
        return order[1:] + order[:1]

    def body(self):
        if not self.items:
            return [para(self.EMPTY, self.theme.body)]
        w, style = self.ctx.width, self.theme.body
        rows = []
        for n, (left, right_index) in enumerate(zip(self.items, self.order, strict=True)):
            right = text(self.items[right_index], "right")
            rows.append(
                [
                    para(f"{n + 1}. {text(left, 'left')}", style),
                    para("•", style),
                    "",
                    para("•", style),
                    para(f"{ascii_uppercase[n % 26]}. {right}", style),
                ]
            )
        table = Table(rows, colWidths=[w * 0.4, w * 0.05, w * 0.1, w * 0.05, w * 0.4])
        table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                    ("TOPPADDING", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        return [table]

    def answers(self):
        letter_of = {
            item_index: ascii_uppercase[pos % 26] for pos, item_index in enumerate(self.order)
        }
        return self.numbered_answers(
            [
                f"{letter_of[n]}. {text(item, 'right')}  (for {text(item, 'left')})"
                for n, item in enumerate(self.items)
            ]
        )


def _options(item: dict) -> list[str]:
    options = item.get("options", [])
    return [str(o) for o in options] if isinstance(options, list) else []


class MultipleChoice(Builder):
    has_answer_key = True

    def body(self):
        out: list[Flowable] = []
        for n, item in enumerate(self.items, 1):
            block = [para(f"{n}. {text(item, 'prompt')}", self.theme.body)]
            block += [
                para(f"      ({letter})  {option}", self.theme.body)
                for letter, option in zip(ascii_lowercase, _options(item), strict=False)
            ]
            out += [KeepTogether(block), self.gap()]
        return out

    def answers(self):
        keys = []
        for item in self.items:
            options, answer = _options(item), text(item, "answer")
            keys.append(
                f"({ascii_lowercase[options.index(answer)]}) {answer}"
                if answer in options
                else answer
            )
        return self.numbered_answers(keys)


class TrueFalse(Builder):
    has_answer_key = True

    def body(self):
        if not self.items:
            return [para(self.EMPTY, self.theme.body)]
        w, style = self.ctx.width, self.theme.body
        rows = [
            [
                para(f"{n}. {text(item, 'statement')}", style),
                para("True", style),
                para("False", style),
            ]
            for n, item in enumerate(self.items, 1)
        ]
        table = Table(rows, colWidths=[w * 0.7, w * 0.15, w * 0.15])
        table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                    ("BOX", (1, 0), (1, -1), 0.8, GUIDE),
                    ("BOX", (2, 0), (2, -1), 0.8, GUIDE),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.5, GUIDE),
                    ("TOPPADDING", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        return [table]

    def answers(self):
        return self.numbered_answers([text(i, "answer") for i in self.items])


DIRECTION_NAMES = {
    EAST: "across",
    SOUTH: "down",
    SOUTH_EAST: "diagonally down",
    NORTH_EAST: "diagonally up",
    WEST: "backwards",
    NORTH: "up",
    NORTH_WEST: "diagonally up and backwards",
    SOUTH_WEST: "diagonally down and backwards",
}


class WordSearchBuilder(Builder):
    has_answer_key = True

    def __init__(self, items, ctx):
        super().__init__(items, ctx)
        self.puzzle = build_word_search(
            [text(i, "word") for i in self.items], ctx.age_group, ctx.seed
        )

    def _grid(self, solution: bool) -> Table:
        size = self.puzzle.size
        cell = min(self.theme.grid_cell, self.ctx.width / size)
        font_size = cell * 0.55
        solved = self.puzzle.solution_cells() if solution else set()
        style = _grid_style(self.theme, font_size)
        regular = self.theme.body.fontName
        rows = [
            [
                Paragraph(
                    f'<font name="{BOLD if (r, c) in solved else regular}">{letter}</font>', style
                )
                for c, letter in enumerate(row)
            ]
            for r, row in enumerate(self.puzzle.grid)
        ]
        table = Table(rows, colWidths=[cell] * size, rowHeights=[cell] * size)
        style = [
            ("GRID", (0, 0), (-1, -1), 0.4, GUIDE),
            ("BOX", (0, 0), (-1, -1), 1.2, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]
        style += [("BACKGROUND", (c, r), (c, r), SHADE) for r, c in solved]
        table.setStyle(TableStyle(style))
        return table

    def _word_list(self) -> Table:
        words = self.puzzle.words
        columns = 3
        rows = [words[i : i + columns] for i in range(0, len(words), columns)]
        rows[-1] += [""] * (columns - len(rows[-1]))
        table = Table(
            [[para(f"[  ]  {w}", self.theme.body) if w else "" for w in row] for row in rows],
            colWidths=[self.ctx.width / columns] * columns,
        )
        table.setStyle(TableStyle([("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        return table

    def body(self):
        if not self.puzzle.words:
            return [para(self.EMPTY, self.theme.body)]
        return [
            self._grid(False),
            self.gap(1.5),
            para("Find these words:", self.theme.heading),
            self._word_list(),
        ]

    def answers(self):
        if not self.puzzle.words:
            return []
        out: list[Flowable] = [self._grid(True), self.gap(1.5)]
        out += self.numbered_answers(
            [
                f"{p.word}: row {p.row + 1}, column {p.col + 1}, {DIRECTION_NAMES[p.direction]}"
                for p in self.puzzle.placements
            ]
        )
        return out


def _grid_style(theme: Theme, size: float):
    style = theme.body.clone("WsGrid")
    style.fontSize, style.leading, style.alignment = size, size * 1.1, 1
    return style


class VerseTracing(Builder):
    """Scripture in its own shaded block (never mixed with AI text), then trace and write it."""

    def _scripture_block(self, reference: str, verse: str) -> Table:
        block = Table(
            [[para(reference, self.theme.heading)], [para(verse, self.theme.scripture)]],
            colWidths=[self.ctx.width],
        )
        block.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), SCRIPTURE_BG),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, SCRIPTURE_EDGE),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 10),
                ]
            )
        )
        return block

    def body(self):
        out: list[Flowable] = []
        w, size = self.ctx.width, self.theme.trace_size
        for item in self.items:
            reference, verse = text(item, "reference"), text(item, "text")
            out += [
                self._scripture_block(reference, verse or "(Verse text unavailable.)"),
                self.gap(),
            ]
            if verse:
                rows = guide_rows(verse, w, size, "trace")
                out.append(para("Trace the verse:", self.theme.heading))
                out += rows + guide_rows(reference, w, size, "trace")
                out.append(para("Now write it yourself:", self.theme.heading))
                out += blank_rows(w, size, max(2, len(rows)))
            else:
                out += blank_rows(w, size, 3)
            out.append(self.gap(1.5))
        return out


class Handwriting(Builder):
    def body(self):
        out: list[Flowable] = []
        w, size = self.ctx.width, self.theme.trace_size
        for n, item in enumerate(self.items, 1):
            line = text(item, "text")
            out.append(para(f"{n}. Copy: {line}", self.theme.heading))
            out += guide_rows(line, w, size, "model")
            out += guide_rows(line, w, size, "trace")
            out += blank_rows(w, size, 2)
            out.append(self.gap(1.2))
        return out


class Coloring(Builder):
    CAPTION_SIZE = {"3-5": 40, "6-8": 34, "9-12": 28}

    def body(self):
        out: list[Flowable] = []
        for n, item in enumerate(self.items):
            if n:
                out.append(PageBreak())
            out += [
                para(f"Draw and color: {text(item, 'scene')}", self.theme.heading),
                self.gap(0.5),
                ColoringFrame(self.ctx.width, self.ctx.height * 0.55),
                self.gap(1.2),
                OutlinedText(
                    text(item, "caption"),
                    self.ctx.width,
                    self.CAPTION_SIZE.get(self.ctx.age_group, 34),
                ),
                para("Color in the letters, too!", _muted(self.theme)),
            ]
        return out


def _muted(theme: Theme):
    style = theme.body.clone("WsMuted")
    style.textColor, style.alignment = MUTED, 1
    return style


class Generic(Builder):
    def body(self):
        return [para(json.dumps(item, ensure_ascii=False), self.theme.body) for item in self.items]


BUILDERS: dict[str, type[Builder]] = {
    "fill_in_blanks": FillInBlanks,
    "match_following": MatchFollowing,
    "multiple_choice": MultipleChoice,
    "true_false": TrueFalse,
    "word_search": WordSearchBuilder,
    "verse_tracing": VerseTracing,
    "handwriting": Handwriting,
    "coloring": Coloring,
}
