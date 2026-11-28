"""Fonts, page sizes and age-aware text styles for worksheet PDFs."""

from dataclasses import dataclass
from functools import cache
from pathlib import Path

import reportlab
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

PAGE_SIZES: dict[str, tuple[float, float]] = {"letter": LETTER, "a4": A4}

REGULAR = "WsSans"
BOLD = "WsSans-Bold"

INK = colors.HexColor("#222222")
MUTED = colors.HexColor("#666666")
GUIDE = colors.HexColor("#9DB4CF")
TRACE = colors.HexColor("#9A9A9A")
SCRIPTURE_BG = colors.HexColor("#F3EFE2")
SCRIPTURE_EDGE = colors.HexColor("#B59E5F")
SHADE = colors.HexColor("#D9D9D9")

_VERA_DIR = Path(reportlab.__file__).parent / "fonts"


class PageSizeError(ValueError):
    pass


def page_size(name: str | None = None) -> tuple[float, float]:
    key = (name or settings.WORKSHEET_PAGE_SIZE).strip().lower()
    if key not in PAGE_SIZES:
        raise PageSizeError(f"Unknown page size '{name}'. Use one of: {', '.join(PAGE_SIZES)}.")
    return PAGE_SIZES[key]


def _font_file(configured: str, fallback: str) -> Path:
    path = Path(configured) if configured else None
    return path if path and path.is_file() else _VERA_DIR / fallback


@cache
def register_fonts() -> None:
    """Register the worksheet font family once per process (TTF, so text stays extractable)."""
    pdfmetrics.registerFont(
        TTFont(REGULAR, str(_font_file(settings.WORKSHEET_FONT_REGULAR, "Vera.ttf")))
    )
    pdfmetrics.registerFont(
        TTFont(BOLD, str(_font_file(settings.WORKSHEET_FONT_BOLD, "VeraBd.ttf")))
    )
    pdfmetrics.registerFontFamily(
        REGULAR, normal=REGULAR, bold=BOLD, italic=REGULAR, boldItalic=BOLD
    )


@dataclass(frozen=True)
class Theme:
    """Text sizes for one age group: younger children get bigger letters and more room."""

    body_size: float
    trace_size: float
    grid_cell: float

    @classmethod
    def for_age_group(cls, code: str) -> "Theme":
        return _THEMES.get(code, _THEMES["6-8"])

    def _style(self, name: str, size: float, **kw) -> ParagraphStyle:
        return ParagraphStyle(
            name,
            fontName=kw.pop("fontName", REGULAR),
            fontSize=size,
            leading=size * 1.4,
            textColor=kw.pop("textColor", INK),
            **kw,
        )

    @property
    def body(self) -> ParagraphStyle:
        return self._style("WsBody", self.body_size)

    @property
    def meta(self) -> ParagraphStyle:
        return self._style("WsMeta", 9, textColor=MUTED)

    @property
    def title(self) -> ParagraphStyle:
        return self._style("WsTitle", self.body_size + 8, fontName=BOLD, alignment=1, spaceAfter=4)

    @property
    def heading(self) -> ParagraphStyle:
        return self._style(
            "WsHeading", self.body_size + 1, fontName=BOLD, spaceBefore=4, spaceAfter=4
        )

    @property
    def section(self) -> ParagraphStyle:
        return self._style("WsSection", self.body_size + 4, fontName=BOLD, spaceAfter=8)

    @property
    def scripture(self) -> ParagraphStyle:
        return self._style("WsScripture", self.body_size + 1)


_THEMES = {
    "3-5": Theme(body_size=16, trace_size=34, grid_cell=30),
    "6-8": Theme(body_size=14, trace_size=28, grid_cell=26),
    "9-12": Theme(body_size=12, trace_size=22, grid_cell=22),
}
