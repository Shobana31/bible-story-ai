"""Custom ReportLab flowables: handwriting guide rows, dotted tracing text and coloring art.

Text is always drawn as real PDF text (even the dotted and outlined letters), so
pypdf can extract it and tests can check the worksheet is complete.
"""

import math

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Flowable

from .theme import BOLD, GUIDE, INK, REGULAR, TRACE

# Text render modes (PDF spec): 0 fill, 1 stroke (outline only).
FILL, STROKE = 0, 1


def wrap_lines(text: str, font: str, size: float, width: float) -> list[str]:
    return simpleSplit(" ".join(str(text).split()), font, size, width) or [""]


class GuideRow(Flowable):
    """One row of handwriting guides (top, dashed middle, baseline), optionally with text.

    mode: "model" shows the text in ink, "trace" in dotted grey letters to trace over,
    "blank" leaves the row empty for the child's own writing.
    """

    def __init__(self, width: float, size: float, text: str = "", mode: str = "blank"):
        super().__init__()
        self.width, self.size, self.text, self.mode = width, size, text, mode
        self.height = size * 1.75

    def wrap(self, avail_width, avail_height):
        return self.width, self.height

    def draw(self):
        c, s = self.canv, self.size
        baseline = s * 0.45
        top = baseline + s * 0.72
        middle = baseline + s * 0.5 * 0.72 * 1.05

        c.saveState()
        c.setStrokeColor(GUIDE)
        c.setLineWidth(0.8)
        c.line(0, top, self.width, top)
        c.line(0, baseline, self.width, baseline)
        c.setDash(4, 3)
        c.setLineWidth(0.5)
        c.line(0, middle, self.width, middle)
        c.restoreState()

        if self.mode == "blank" or not self.text:
            return
        c.saveState()
        text = c.beginText(4, baseline)
        text.setFont(REGULAR, s)
        if self.mode == "trace":
            c.setStrokeColor(TRACE)
            c.setLineWidth(max(0.6, s / 26))
            c.setLineCap(1)  # round caps turn tiny dashes into dots
            c.setDash(0.1, s / 9)
            text.setTextRenderMode(STROKE)
        else:
            text.setFillColor(INK)
        text.textOut(self.text)
        c.drawText(text)
        c.restoreState()


def guide_rows(text: str, width: float, size: float, mode: str) -> list[GuideRow]:
    """Wrap text onto as many guide rows as it needs (each row paginates on its own)."""
    return [
        GuideRow(width, size, line, mode) for line in wrap_lines(text, REGULAR, size, width - 8)
    ]


def blank_rows(width: float, size: float, count: int) -> list[GuideRow]:
    """Empty guide rows (fresh instances: a flowable must not appear twice in one story)."""
    return [GuideRow(width, size) for _ in range(count)]


class OutlinedText(Flowable):
    """Large hollow letters for children to color in."""

    def __init__(self, text: str, width: float, size: float = 40):
        super().__init__()
        self.width, self.size = width, size
        self.lines = wrap_lines(text, BOLD, size, width)
        self.height = len(self.lines) * size * 1.25

    def wrap(self, avail_width, avail_height):
        return self.width, self.height

    def draw(self):
        c, s = self.canv, self.size
        c.saveState()
        c.setStrokeColor(INK)
        c.setLineWidth(1.2)
        for n, line in enumerate(self.lines):
            x = (self.width - stringWidth(line, BOLD, s)) / 2
            text = c.beginText(x, self.height - (n + 1) * s * 1.25 + s * 0.3)
            text.setFont(BOLD, s)
            text.setTextRenderMode(STROKE)
            text.textOut(line)
            c.drawText(text)
        c.restoreState()


class ColoringFrame(Flowable):
    """A drawing area with a border of outline stars, hearts and flowers to color."""

    def __init__(self, width: float, height: float):
        super().__init__()
        self.width, self.wanted = width, height
        self.height = height

    def wrap(self, avail_width, avail_height):
        self.height = max(120, min(self.wanted, avail_height))
        return self.width, self.height

    def draw(self):
        c, w, h = self.canv, self.width, self.height
        c.saveState()
        c.setStrokeColor(INK)
        c.setLineWidth(2)
        c.roundRect(0, 0, w, h, 18, stroke=1, fill=0)
        c.setLineWidth(1.2)
        shapes = [_star, _heart, _flower]
        corners = [(28, 28), (w - 28, 28), (28, h - 28), (w - 28, h - 28)]
        for n, (x, y) in enumerate(corners):
            shapes[n % 3](c, x, y, 16)
        steps = max(1, int((w - 120) // 70))
        for n in range(steps):
            x = 60 + (w - 120) * (n + 0.5) / steps
            shapes[(n + 1) % 3](c, x, h - 26, 10)
            shapes[(n + 2) % 3](c, x, 26, 10)
        c.restoreState()


def _star(c, x, y, r):
    path = c.beginPath()
    for i in range(10):
        angle = math.pi / 2 + i * math.pi / 5
        radius = r if i % 2 == 0 else r * 0.45
        px, py = x + radius * math.cos(angle), y + radius * math.sin(angle)
        path.moveTo(px, py) if i == 0 else path.lineTo(px, py)
    path.close()
    c.drawPath(path, stroke=1, fill=0)


def _heart(c, x, y, r):
    path = c.beginPath()
    path.moveTo(x, y - r)
    path.curveTo(x - r * 1.6, y + r * 0.2, x - r * 0.6, y + r * 1.3, x, y + r * 0.45)
    path.curveTo(x + r * 0.6, y + r * 1.3, x + r * 1.6, y + r * 0.2, x, y - r)
    path.close()
    c.drawPath(path, stroke=1, fill=0)


def _flower(c, x, y, r):
    for i in range(5):
        angle = i * 2 * math.pi / 5
        c.circle(x + r * 0.55 * math.cos(angle), y + r * 0.55 * math.sin(angle), r * 0.42)
    c.circle(x, y, r * 0.3)
