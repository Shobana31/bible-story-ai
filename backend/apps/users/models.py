from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Project user (parent or teacher). Signs in with email + password."""

    class Role(models.TextChoices):
        PARENT = "parent", "Parent"
        TEACHER = "teacher", "Teacher"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PARENT)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]
