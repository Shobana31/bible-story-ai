"""`manage.py runserver` on port 8001 by default.

Port 8000 is often taken by other local Django projects, so this project
uses 8001 to avoid clashes. Pass an explicit address/port to override.

Extends the staticfiles runserver (which serves static files in DEBUG) and
relies on apps.core being listed before django.contrib.staticfiles in
INSTALLED_APPS so this command takes priority.
"""

from django.contrib.staticfiles.management.commands.runserver import (
    Command as StaticfilesRunserverCommand,
)


class Command(StaticfilesRunserverCommand):
    default_port = "8001"
