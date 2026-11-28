"""Word-search grid generator.

Pure Python and deterministic for a given seed, so a worksheet's grid and its
answer key always agree and tests can check every placement.
"""

import random
import re
import string
from dataclasses import dataclass, field

# (row step, column step)
EAST, SOUTH, SOUTH_EAST, NORTH_EAST = (0, 1), (1, 0), (1, 1), (-1, 1)
WEST, NORTH, NORTH_WEST, SOUTH_WEST = (0, -1), (-1, 0), (-1, -1), (1, -1)

# Younger children only read left to right and top to bottom.
DIRECTIONS_BY_AGE: dict[str, tuple[tuple[int, int], ...]] = {
    "3-5": (EAST, SOUTH),
    "6-8": (EAST, SOUTH, SOUTH_EAST),
    "9-12": (EAST, SOUTH, SOUTH_EAST, NORTH_EAST, WEST, NORTH, NORTH_WEST, SOUTH_WEST),
}
MIN_SIZE_BY_AGE = {"3-5": 8, "6-8": 10, "9-12": 12}
MAX_SIZE = 18


@dataclass(frozen=True)
class Placement:
    word: str
    row: int
    col: int
    direction: tuple[int, int]

    def cells(self) -> list[tuple[int, int]]:
        dr, dc = self.direction
        return [(self.row + dr * i, self.col + dc * i) for i in range(len(self.word))]


@dataclass
class WordSearch:
    size: int
    grid: list[list[str]]
    placements: list[Placement] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    @property
    def words(self) -> list[str]:
        return [p.word for p in self.placements]

    def solution_cells(self) -> set[tuple[int, int]]:
        return {cell for p in self.placements for cell in p.cells()}


def clean_words(raw: list[str]) -> list[str]:
    """Upper-case letters only, no duplicates, in the original order."""
    seen: dict[str, None] = {}
    for word in raw:
        cleaned = re.sub(r"[^A-Za-z]", "", str(word)).upper()
        if len(cleaned) >= 2:
            seen.setdefault(cleaned, None)
    return list(seen)


def _try_place(grid, word, directions, rng, attempts=300) -> Placement | None:
    size = len(grid)
    for _ in range(attempts):
        direction = rng.choice(directions)
        placement = Placement(word, rng.randrange(size), rng.randrange(size), direction)
        cells = placement.cells()
        if all(
            0 <= r < size and 0 <= c < size and grid[r][c] in ("", letter)
            for (r, c), letter in zip(cells, word, strict=True)
        ):
            for (r, c), letter in zip(cells, word, strict=True):
                grid[r][c] = letter
            return placement
    return None


def build_word_search(raw_words: list[str], age_group: str = "6-8", seed: object = 0) -> WordSearch:
    words = clean_words(raw_words)
    directions = DIRECTIONS_BY_AGE.get(age_group, DIRECTIONS_BY_AGE["6-8"])
    fits = [w for w in words if len(w) <= MAX_SIZE]
    skipped = [w for w in words if len(w) > MAX_SIZE]
    longest = max((len(w) for w in fits), default=0)
    start = min(MAX_SIZE, max(MIN_SIZE_BY_AGE.get(age_group, 10), longest))

    rng = random.Random(str(seed))
    # Longest words first: they are the hardest to fit. Grow the grid when a word won't fit.
    order = sorted(fits, key=lambda w: (-len(w), w))
    for size in range(start, MAX_SIZE + 1):
        grid = [["" for _ in range(size)] for _ in range(size)]
        placed = [_try_place(grid, w, directions, rng) for w in order]
        if all(placed) or size == MAX_SIZE:
            break

    by_word = {p.word: p for p in placed if p}
    skipped += [w for w in order if w not in by_word]
    for row in grid:
        for c, letter in enumerate(row):
            if not letter:
                row[c] = rng.choice(string.ascii_uppercase)
    # Keep the word list in the worksheet's own order.
    placements = [by_word[w] for w in fits if w in by_word]
    return WordSearch(size=size, grid=grid, placements=placements, skipped=skipped)
