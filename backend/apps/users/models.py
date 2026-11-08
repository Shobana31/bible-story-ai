from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Project user (parent or teacher).

    Defined from the first migration so profile fields can be added later
    without a painful swap of the auth user model.
    """

    class Role(models.TextChoices):
        PARENT = "parent", "Parent"
        TEACHER = "teacher", "Teacher"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PARENT)
