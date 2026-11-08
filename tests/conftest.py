import pytest

from tests.clients.api_client import ApiClient


@pytest.fixture(scope="session")
def api() -> ApiClient:
    """HTTP client for a running backend (live tests)."""
    return ApiClient()
