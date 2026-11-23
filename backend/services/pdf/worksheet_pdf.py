"""Printable worksheet PDFs (basic layouts).

Phase 2 gives every worksheet type a simple, readable layout so the PDF
endpoint works end to end. Phase 5 replaces these with richer builders
(word-search grid, dotted tracing font, coloring outlines).

All user/AI text is escaped before it reaches ReportLab's mini-markup.
"""

import json
from collections.abc import Callable
from io import BytesIO
from string import ascii_lowercase, ascii_uppercase
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.core.translations import copyright_notice

Items = list[dict[str, Any]]

_styles = getSampleStyleSheet()
BODY = ParagraphStyle("WsBody", parent=_styles["BodyText"], fontSize=13, leading=18)
META = ParagraphStyle("WsMeta", parent=BODY, fontSize=10, textColor=colors.grey)
HEADING = ParagraphStyle("WsHeading", parent=_styles["Heading3"], spaceBefore=6)
TRACE = ParagraphStyle(
    "WsTrace", parent=BODY, fontSize=26, leading=40, textColor=colors.HexColor("#BBBBBB")
)


def _p(text: Any, style: ParagraphStyle = BODY) -> Paragraph:
    return Paragraph(escape(str(text)), style)


def _lines(count: int, width: float = 6.5 * inch) -> Table:
    table = Table([[""] for _ in range(count)], colWidths=[width], rowHeights=[28] * count)
    table.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.6, colors.grey)]))
    return table


# --- layouts per worksheet type ------------------------------------------
def _fill_in_blanks(items: Items) -> list[Flowable]:
    out: list[Flowable] = []
    for i, item in enumerate(items, 1):
        out += [_p(f"{i}. {item.get('sentence', '')}"), Spacer(1, 10)]
    return out


def _match_following(items: Items) -> list[Flowable]:
    rights = list(reversed(items))
    rows = [
        [
            _p(f"{i}. {left.get('left', '')}"),
            "",
            _p(f"{ascii_uppercase[j]}. {right.get('right', '')}"),
        ]
        for i, (left, (j, right)) in enumerate(zip(items, enumerate(rights), strict=True), 1)
    ]
    table = Table(rows, colWidths=[2.8 * inch, 0.9 * inch, 2.8 * inch])
    table.setStyle(
        TableStyle(
            [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BOTTOMPADDING", (0, 0), (-1, -1), 12)]
        )
    )
    return [table]


def _multiple_choice(items: Items) -> list[Flowable]:
    out: list[Flowable] = []
    for i, item in enumerate(items, 1):
        out.append(_p(f"{i}. {item.get('prompt', '')}"))
        for letter, option in zip(ascii_lowercase, item.get("options", []), strict=False):
            out.append(_p(f"    {letter}) {option}"))
        out.append(Spacer(1, 10))
    return out


def _true_false(items: Items) -> list[Flowable]:
    out: list[Flowable] = []
    for i, item in enumerate(items, 1):
        out += [_p(f"{i}. {item.get('statement', '')}"), _p("True  /  False", META), Spacer(1, 10)]
    return out


def _word_search(items: Items) -> list[Flowable]:
    words = [str(item.get("word", "")) for item in items]
    return [_p("Words to find:"), _p("  ·  ".join(words), HEADING)]


def _verse_tracing(items: Items) -> list[Flowable]:
    out: list[Flowable] = []
    for item in items:
        out.append(_p(item.get("reference", ""), HEADING))
        text = item.get("text", "")
        out.append(_p(text, TRACE) if text else _lines(3))
        out.append(Spacer(1, 12))
    return out


def _handwriting(items: Items) -> list[Flowable]:
    out: list[Flowable] = []
    for item in items:
        out += [_p(item.get("text", "")), _lines(2), Spacer(1, 12)]
    return out


def _coloring(items: Items) -> list[Flowable]:
    out: list[Flowable] = []
    for item in items:
        box = Table([[""]], colWidths=[6.5 * inch], rowHeights=[5 * inch])
        box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, colors.black)]))
        out += [
            _p(item.get("scene", ""), HEADING),
            box,
            Spacer(1, 6),
            _p(item.get("caption", ""), META),
        ]
    return out


def _generic(items: Items) -> list[Flowable]:
    return [_p(json.dumps(item, ensure_ascii=False)) for item in items]


LAYOUTS: dict[str, Callable[[Items], list[Flowable]]] = {
    "fill_in_blanks": _fill_in_blanks,
    "match_following": _match_following,
    "multiple_choice": _multiple_choice,
    "true_false": _true_false,
    "word_search": _word_search,
    "verse_tracing": _verse_tracing,
    "handwriting": _handwriting,
    "coloring": _coloring,
}


# --- answer keys ----------------------------------------------------------
def _mcq_key(item: dict) -> str:
    options, answer = item.get("options", []), item.get("answer", "")
    if answer in options:
        return f"{ascii_lowercase[options.index(answer)]}) {answer}"
    return str(answer)


ANSWER_KEYS: dict[str, Callable[[Items], list[str]]] = {
    "fill_in_blanks": lambda items: [str(i.get("answer", "")) for i in items],
    "match_following": lambda items: [
        f"{ascii_uppercase[len(items) - 1 - n]}" for n in range(len(items))
    ],
    "multiple_choice": lambda items: [_mcq_key(i) for i in items],
    "true_false": lambda items: [str(i.get("answer", "")) for i in items],
}


def build_worksheet_pdf(worksheet) -> bytes:
    story = worksheet.story
    notice = copyright_notice(story.translation)
    items: Items = worksheet.content if isinstance(worksheet.content, list) else []

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=inch,
        rightMargin=inch,
        topMargin=0.75 * inch,
        bottomMargin=inch,
        title=worksheet.title,
        author="Bible Story AI",
    )

    flow: list[Flowable] = [
        _p(worksheet.title, _styles["Title"]),
        _p("Name: ________________________    Date: ______________"),
        Spacer(1, 4),
        _p(f"{story.bible_reference} ({story.translation}) · Ages {story.age_group.code}", META),
        Spacer(1, 8),
        _p(worksheet.instructions, HEADING),
        Spacer(1, 6),
    ]
    flow += LAYOUTS.get(worksheet.worksheet_type, _generic)(items)

    key_builder = ANSWER_KEYS.get(worksheet.worksheet_type)
    if worksheet.include_answer_key and key_builder and items:
        flow += [PageBreak(), _p("Answer Key", _styles["Heading2"])]
        flow += [_p(f"{n}. {answer}") for n, answer in enumerate(key_builder(items), 1)]

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        center = LETTER[0] / 2
        if notice:
            canvas.drawCentredString(center, 0.6 * inch, notice)
        canvas.drawCentredString(center, 0.45 * inch, f"Bible Story AI · Page {doc_.page}")
        canvas.restoreState()

    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
