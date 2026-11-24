from django.db import migrations

from apps.bible.seed import seed_books


def seed(apps, schema_editor):
    seed_books(apps.get_model("bible", "Book"), apps.get_model("bible", "Chapter"))


def unseed(apps, schema_editor):
    apps.get_model("bible", "Book").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("bible", "0001_initial")]

    operations = [migrations.RunPython(seed, unseed)]
