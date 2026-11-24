"""manage.py load_bible [KJV BSB NKJV] [--file PATH]

Loads Bible text into PostgreSQL. With no arguments it loads KJV and BSB from
backend/data/bibles/ and NKJV from the private file, if that file exists.
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.core.translations import Translation
from services.bible.loader import BibleLoadError, default_source, load_file


class Command(BaseCommand):
    help = "Load Bible translations (KJV, BSB, NKJV) into the database."

    def add_arguments(self, parser):
        parser.add_argument(
            "translations", nargs="*", metavar="TRANSLATION", help="KJV, BSB or NKJV"
        )
        parser.add_argument("--file", help="Load from this file (one translation only).")

    def handle(self, *args, translations, file, **options):
        explicit = bool(translations)
        translations = [code.upper() for code in translations]
        unknown = sorted(set(translations) - set(Translation.values))
        if unknown:
            raise CommandError(
                f"Unknown translation(s): {', '.join(unknown)}. Use KJV, BSB or NKJV."
            )
        translations = translations or Translation.values
        if file and len(translations) != 1:
            raise CommandError(
                "--file needs exactly one translation, e.g. load_bible NKJV --file …"
            )

        for code in translations:
            source = Path(file) if file else default_source(code)
            if not explicit and code == Translation.NKJV and not source.exists():
                self.stdout.write(
                    f"NKJV: skipped, {source} not found (NKJV requests fall back to BSB)."
                )
                continue
            try:
                count = load_file(code, source)
            except BibleLoadError as err:
                raise CommandError(f"{code}: {err}") from err
            self.stdout.write(self.style.SUCCESS(f"{code}: loaded {count} verses from {source}"))
