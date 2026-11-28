"""HTTP client used by the API tests (pytest + requests).

Wraps a requests.Session with the base URL, JSON headers and JWT handling, so
tests read as API calls rather than HTTP plumbing.
"""

import os

import requests


class ApiClient:
    def __init__(self, base_url: str | None = None, timeout: float = 10.0):
        default = os.getenv("API_BASE_URL", "http://localhost:8001")
        self.base_url = (base_url or default).rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        self.email: str | None = None

    # --- auth -----------------------------------------------------------
    def set_token(self, access_token: str) -> None:
        self.session.headers["Authorization"] = f"Bearer {access_token}"

    def clear_token(self) -> None:
        self.session.headers.pop("Authorization", None)

    def register(self, email: str, password: str, **extra) -> requests.Response:
        return self.post(
            "/api/auth/register/", json={"email": email, "password": password, **extra}
        )

    def login(self, email: str, password: str) -> requests.Response:
        response = self.post("/api/auth/login/", json={"email": email, "password": password})
        if response.status_code == 200:
            self.set_token(response.json()["access"])
            self.email = email
        return response

    # --- verbs ----------------------------------------------------------
    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def get(self, path: str, **kwargs) -> requests.Response:
        return self.session.get(self._url(path), **{"timeout": self.timeout, **kwargs})

    def post(self, path: str, json=None, **kwargs) -> requests.Response:
        return self.session.post(self._url(path), json=json, **{"timeout": self.timeout, **kwargs})

    def patch(self, path: str, json=None, **kwargs) -> requests.Response:
        return self.session.patch(self._url(path), json=json, **{"timeout": self.timeout, **kwargs})

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self.session.delete(self._url(path), **{"timeout": self.timeout, **kwargs})
