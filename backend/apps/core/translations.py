"""Supported Bible translations and their copyright notices."""

from django.conf import settings
from django.db import models


class Translation(models.TextChoices):
    KJV = "KJV", "King James Version"
    BSB = "BSB", "Berean Standard Bible"
    NKJV = "NKJV", "New King James Version"


NKJV_NOTICE = (
    "Scripture taken from the New King James Version®. Copyright © 1982 by "
    "Thomas Nelson. Used by permission. All rights reserved."
)

COPYRIGHT_NOTICES: dict[str, str] = {Translation.NKJV: NKJV_NOTICE}


def copyright_notice(code: str) -> str:
    """Notice that must accompany scripture in this translation ("" if none)."""
    return COPYRIGHT_NOTICES.get(code, "")


def default_translation() -> str:
    return settings.DEFAULT_TRANSLATION
