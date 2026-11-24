"""Shared fixtures.

API and DB tests talk HTTP (requests) to a real Django server started by
pytest-django's `live_server`, backed by an isolated test database that is
emptied after every test. Tests marked `live` instead target an already
running backend at API_BASE_URL.
"""

import uuid

import pytest
from django.core.cache import cache
from django.db.backends.base.introspection import BaseDatabaseIntrospection

from apps.age_groups.seed import seed_age_groups
from tests.api.helpers import TEST_PASSWORD
from tests.bible_data import NKJV_STUB_PASSAGES, load_test_bibles
from tests.clients.api_client import ApiClient

BIBLE_TABLE_PREFIX = "bible_"


@pytest.fixture(scope="session")
def bible_data(django_db_setup, django_db_blocker):
    """Load KJV, BSB and a stand-in NKJV once per session, and keep them.

    live_server tests empty every table after each test. Bible text is
    read-only reference data, so its tables are left out of that flush
    instead of reloading ~62,000 verses per test.
    """
    original = BaseDatabaseIntrospection.django_table_names

    def without_bible_tables(self, *args, **kwargs):
        tables = original(self, *args, **kwargs)
        return [t for t in tables if not t.startswith(BIBLE_TABLE_PREFIX)]

    with django_db_blocker.unblock():
        counts = load_test_bibles()
    BaseDatabaseIntrospection.django_table_names = without_bible_tables
    yield counts
    BaseDatabaseIntrospection.django_table_names = original


@pytest.fixture(autouse=True)
def translation_settings(settings):
    """Pin the translation settings so results don't depend on .env or CI env vars."""
    settings.DEFAULT_TRANSLATION = "NKJV"
    settings.FALLBACK_TRANSLATION = "BSB"


@pytest.fixture(scope="session")
def nkjv_stub_passages() -> list[str]:
    return NKJV_STUB_PASSAGES


@pytest.fixture(scope="session")
def external_api() -> ApiClient:
    """Client for an already-running backend at API_BASE_URL (tests marked `live`)."""
    return ApiClient()


@pytest.fixture
def api(live_server, bible_data) -> ApiClient:
    """Anonymous client. Re-seeds reference data the per-test flush removes."""
    seed_age_groups()
    cache.clear()  # reset throttle counters between tests
    return ApiClient(base_url=live_server.url)


@pytest.fixture
def make_user(api, live_server):
    """Factory: register a new user and return a client signed in as them."""

    def _make(**profile) -> ApiClient:
        client = ApiClient(base_url=live_server.url)
        email = profile.pop("email", f"user-{uuid.uuid4().hex[:10]}@example.test")
        registered = client.register(email=email, password=TEST_PASSWORD, **profile)
        assert registered.status_code == 201, registered.text
        logged_in = client.login(email, TEST_PASSWORD)
        assert logged_in.status_code == 200, logged_in.text
        return client

    return _make


@pytest.fixture
def auth_api(make_user) -> ApiClient:
    return make_user(first_name="Grace", role="teacher")


@pytest.fixture
def other_api(make_user) -> ApiClient:
    """A second, unrelated user, for ownership/isolation tests."""
    return make_user(first_name="Other")
