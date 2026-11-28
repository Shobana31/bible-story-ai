"""The word-search grid generator: every word is placed, readable and age-appropriate."""

import pytest

from services.pdf.word_search import (
    DIRECTIONS_BY_AGE,
    MAX_SIZE,
    MIN_SIZE_BY_AGE,
    build_word_search,
    clean_words,
)

pytestmark = pytest.mark.unit

WORDS = ["Daniel", "lions", "PRAYER", "king", "angel", "faith", "Darius", "safe"]


def read(puzzle, placement) -> str:
    return "".join(puzzle.grid[r][c] for r, c in placement.cells())


@pytest.mark.parametrize("age_group", list(DIRECTIONS_BY_AGE))
def test_every_word_is_placed_and_spelled_in_the_grid(age_group):
    puzzle = build_word_search(WORDS, age_group, seed="ws-1")

    assert puzzle.words == clean_words(WORDS)
    assert puzzle.skipped == []
    for placement in puzzle.placements:
        assert read(puzzle, placement) == placement.word


@pytest.mark.parametrize("age_group", list(DIRECTIONS_BY_AGE))
def test_directions_match_the_age_group(age_group):
    for seed in range(20):
        puzzle = build_word_search(WORDS, age_group, seed=seed)
        assert {p.direction for p in puzzle.placements} <= set(DIRECTIONS_BY_AGE[age_group])


def test_grid_is_square_full_of_capital_letters_and_at_least_the_minimum_size():
    puzzle = build_word_search(WORDS, "3-5", seed=1)

    assert puzzle.size >= MIN_SIZE_BY_AGE["3-5"]
    assert len(puzzle.grid) == puzzle.size
    for row in puzzle.grid:
        assert len(row) == puzzle.size
        assert all(len(cell) == 1 and cell.isupper() for cell in row)


def test_same_seed_gives_the_same_grid_and_a_new_seed_a_new_one():
    first = build_word_search(WORDS, "9-12", seed="a")

    assert build_word_search(WORDS, "9-12", seed="a").grid == first.grid
    assert build_word_search(WORDS, "9-12", seed="b").grid != first.grid


def test_grid_grows_to_fit_a_long_word():
    puzzle = build_word_search(["Nebuchadnezzar", "Daniel"], "3-5", seed=1)

    assert puzzle.size >= len("NEBUCHADNEZZAR")
    assert "NEBUCHADNEZZAR" in puzzle.words


def test_words_longer_than_the_largest_grid_are_skipped_not_crashing():
    too_long = "A" * (MAX_SIZE + 1)

    puzzle = build_word_search([too_long, "Daniel"], "6-8", seed=1)

    assert puzzle.words == ["DANIEL"]
    assert puzzle.skipped == [too_long]


def test_words_are_cleaned_and_deduplicated():
    assert clean_words(["Noah's", "noahs", " ark ", "x", "", "7up"]) == ["NOAHS", "ARK", "UP"]


def test_many_words_still_fit():
    words = [
        f"{a}{b}{c}"
        for a, b, c in zip("ABCDEFGHIJKLMNO", "PQRSTUVWXYZABCD", "EFGHIJKLMNOPQRS", strict=True)
    ]

    puzzle = build_word_search(words, "6-8", seed=3)

    assert sorted(puzzle.words) == sorted(words)
