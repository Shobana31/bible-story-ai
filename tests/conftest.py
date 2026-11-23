"""Shared fixtures.

API and DB tests talk HTTP (requests) to a real Django server started by
pytest-django's `live_server`, backed by an isolated test database that is
emptied after every test. Tests marked `live` instead target an already
running backend at API_BASE_URL.
"""

import uuid

import pytest
from django.core.cache import cache

from apps.age_groups.seed import seed_age_groups
from tests.api.helpers import TEST_PASSWORD
from tests.clients.api_client import ApiClient


@pytest.fixture(scope="session")
def external_api() -> ApiClient:
    """Client for an already-running backend at API_BASE_URL (tests marked `live`)."""
    return ApiClient()


@pytest.fixture
def api(live_server) -> ApiClient:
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
