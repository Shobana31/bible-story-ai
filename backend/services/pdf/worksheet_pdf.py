"""Printable worksheet PDFs.

Layout: a header (title, name and date lines, passage, instructions), the
type-specific body from services.pdf.builders, then an answer-key page for
types that have answers. Every page carries a footer with the page number and,
for NKJV, the copyright notice. A4 and Letter are supported.
"""

import hashlib
import json
from io import BytesIO
from xml.sax.saxutils import escape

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

from .builders import BUILDERS, Context, Generic
from .theme import GUIDE, MUTED, REGULAR, Theme, page_size, register_fonts

MARGIN = 0.75 * inch


def _seed(worksheet, items) -> str:
    """Same worksheet + same content → same shuffles and grid; an edit gives a fresh layout."""
    digest = hashlib.sha256(json.dumps(items, sort_keys=True, default=str).encode()).hexdigest()
    return f"{worksheet.pk}:{digest[:16]}"


def _header(worksheet, story, theme: Theme, width: float) -> list[Flowable]:
    name_row = Table(
        [[Paragraph("Name:", theme.body), "", Paragraph("Date:", theme.body), ""]],
        colWidths=[width * 0.14, width * 0.46, width * 0.14, width * 0.26],
    )
    name_row.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (1, 0), (1, 0), 0.8, GUIDE),
                ("LINEBELOW", (3, 0), (3, 0), 0.8, GUIDE),
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
            ]
        )
    )
    return [
        Paragraph(escape(worksheet.title), theme.title),
        Paragraph(
            escape(f"{story.bible_reference} ({story.translation}) · Ages {story.age_group.code}"),
            _centered(theme.meta),
        ),
        Spacer(1, 10),
        name_row,
        Spacer(1, 12),
        Paragraph(escape(worksheet.instructions), theme.heading),
        Spacer(1, 8),
    ]


def _centered(style):
    style = style.clone(style.name + "C")
    style.alignment = 1
    return style


def build_worksheet_pdf(worksheet, size: str | None = None) -> bytes:
    """Render a worksheet. `size` is "letter" or "a4" (default: settings.WORKSHEET_PAGE_SIZE)."""
    register_fonts()
    pagesize = page_size(size)
    story = worksheet.story
    age_group = story.age_group.code
    theme = Theme.for_age_group(age_group)
    notice = copyright_notice(story.translation)
    items = worksheet.content if isinstance(worksheet.content, list) else []

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN + 0.2 * inch,
        title=worksheet.title,
        author="Bible Story AI",
        subject=f"{worksheet.get_worksheet_type_display()} worksheet · {story.bible_reference}",
    )
    ctx = Context(
        theme=theme,
        age_group=age_group,
        width=doc.width,
        height=doc.height,
        seed=_seed(worksheet, items),
    )
    builder = BUILDERS.get(worksheet.worksheet_type, Generic)(items, ctx)

    flow = _header(worksheet, story, theme, doc.width) + builder.body()
    if worksheet.include_answer_key and builder.has_answer_key and items:
        answers = builder.answers()
        if answers:
            flow += [
                PageBreak(),
                Paragraph("Answer Key", theme.section),
                Paragraph(escape(worksheet.title), theme.meta),
                Spacer(1, 10),
                *answers,
            ]

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont(REGULAR, 8)
        canvas.setFillColor(MUTED)
        center = pagesize[0] / 2
        if notice:
            canvas.drawCentredString(center, 0.6 * inch, notice)
        canvas.drawCentredString(center, 0.42 * inch, f"Bible Story AI · Page {doc_.page}")
        canvas.restoreState()

    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
