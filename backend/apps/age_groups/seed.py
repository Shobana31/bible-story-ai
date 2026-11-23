"""Reference data for age groups.

Used by the data migration and by tests (the live-server tests flush the
database between tests, so they re-seed with the same function).
"""

AGE_GROUPS = [
    {
        "code": "3-5",
        "label": "Ages 3-5 (preschool)",
        "min_age": 3,
        "max_age": 5,
        "default_reading_level": "beginner",
        "max_sentence_words": 8,
        "guidance": (
            "Very short sentences and everyday words. Use repetition. Focus on God's "
            "love and care. Leave out frightening detail."
        ),
        "sort_order": 1,
    },
    {
        "code": "6-8",
        "label": "Ages 6-8 (early readers)",
        "min_age": 6,
        "max_age": 8,
        "default_reading_level": "beginner",
        "max_sentence_words": 12,
        "guidance": (
            "Short sentences and concrete language with simple cause and effect. "
            "Handle conflict gently."
        ),
        "sort_order": 2,
    },
    {
        "code": "9-12",
        "label": "Ages 9-12 (confident readers)",
        "min_age": 9,
        "max_age": 12,
        "default_reading_level": "intermediate",
        "max_sentence_words": 18,
        "guidance": (
            "Fuller narrative with some historical context. Include open-ended "
            "reflection questions."
        ),
        "sort_order": 3,
    },
]


def seed_age_groups(model=None) -> None:
    """Create or update the standard age groups (idempotent)."""
    if model is None:
        from apps.age_groups.models import AgeGroup as model  # noqa: N813

    for group in AGE_GROUPS:
        defaults = {k: v for k, v in group.items() if k != "code"}
        model.objects.update_or_create(code=group["code"], defaults=defaults)
