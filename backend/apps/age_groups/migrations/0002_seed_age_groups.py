from django.db import migrations

from apps.age_groups.seed import AGE_GROUPS, seed_age_groups


def seed(apps, schema_editor):
    seed_age_groups(apps.get_model("age_groups", "AgeGroup"))


def unseed(apps, schema_editor):
    model = apps.get_model("age_groups", "AgeGroup")
    model.objects.filter(code__in=[g["code"] for g in AGE_GROUPS]).delete()


class Migration(migrations.Migration):
    dependencies = [("age_groups", "0001_initial")]

    operations = [migrations.RunPython(seed, unseed)]
