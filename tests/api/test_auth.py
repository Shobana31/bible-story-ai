"""Registration, JWT login/refresh and the profile endpoint."""

import pytest

from tests.api.helpers import TEST_PASSWORD
from tests.contracts import RegisterContract, TokenPairContract, UserContract, check

pytestmark = pytest.mark.api


class TestRegister:
    def test_register_returns_profile_without_password(self, api):
        response = api.register("Grace@Example.TEST", TEST_PASSWORD, first_name="Grace")

        assert response.status_code == 201
        body = check(RegisterContract, response.json())
        assert body.email == "grace@example.test"  # normalised to lower case
        assert body.role == "parent"  # default
        assert "password" not in response.text

    def test_register_teacher_role(self, api):
        response = api.register("teacher@example.test", TEST_PASSWORD, role="teacher")

        assert response.status_code == 201
        assert response.json()["role"] == "teacher"

    def test_duplicate_email_is_rejected_case_insensitively(self, api):
        api.register("dup@example.test", TEST_PASSWORD)

        response = api.register("DUP@example.test", TEST_PASSWORD)

        assert response.status_code == 400
        assert "email" in response.json()

    @pytest.mark.parametrize(
        "password",
        ["short1!", "password123", "12345678901"],
        ids=["too-short", "too-common", "all-numeric"],
    )
    def test_weak_passwords_are_rejected(self, api, password):
        response = api.register("weak@example.test", password)

        assert response.status_code == 400
        assert "password" in response.json()

    @pytest.mark.parametrize(
        "body, field",
        [
            ({"password": TEST_PASSWORD}, "email"),
            ({"email": "no-password@example.test"}, "password"),
            ({"email": "not-an-email", "password": TEST_PASSWORD}, "email"),
            ({"email": "x@example.test", "password": TEST_PASSWORD, "role": "admin"}, "role"),
        ],
        ids=["missing-email", "missing-password", "invalid-email", "invalid-role"],
    )
    def test_invalid_registration_payloads(self, api, body, field):
        response = api.post("/api/auth/register/", json=body)

        assert response.status_code == 400
        assert field in response.json()


class TestLogin:
    def test_login_returns_token_pair(self, api):
        api.register("login@example.test", TEST_PASSWORD)

        response = api.login("login@example.test", TEST_PASSWORD)

        assert response.status_code == 200
        check(TokenPairContract, response.json())

    def test_wrong_password_is_401(self, api):
        api.register("login@example.test", TEST_PASSWORD)

        response = api.login("login@example.test", "Wrong-Password-999")

        assert response.status_code == 401

    def test_unknown_user_is_401(self, api):
        assert api.login("nobody@example.test", TEST_PASSWORD).status_code == 401

    def test_refresh_returns_new_access_token(self, api):
        api.register("refresh@example.test", TEST_PASSWORD)
        tokens = api.login("refresh@example.test", TEST_PASSWORD).json()

        response = api.post("/api/auth/refresh/", json={"refresh": tokens["refresh"]})

        assert response.status_code == 200
        assert response.json()["access"]

    def test_invalid_refresh_token_is_401(self, api):
        response = api.post("/api/auth/refresh/", json={"refresh": "not-a-token"})

        assert response.status_code == 401


class TestMe:
    def test_requires_authentication(self, api):
        assert api.get("/api/auth/me/").status_code == 401

    def test_rejects_invalid_token(self, api):
        api.set_token("garbage.token.value")

        assert api.get("/api/auth/me/").status_code == 401

    def test_returns_current_user(self, auth_api):
        response = auth_api.get("/api/auth/me/")

        assert response.status_code == 200
        me = check(UserContract, response.json())
        assert me.email == auth_api.email
        assert me.first_name == "Grace"

    def test_update_profile(self, auth_api):
        response = auth_api.patch("/api/auth/me/", json={"first_name": "Hannah", "role": "parent"})

        assert response.status_code == 200
        assert response.json()["first_name"] == "Hannah"
        assert response.json()["role"] == "parent"

    def test_email_cannot_be_changed(self, auth_api):
        original = auth_api.email

        auth_api.patch("/api/auth/me/", json={"email": "hijack@example.test"})

        assert auth_api.get("/api/auth/me/").json()["email"] == original

    def test_put_is_not_allowed(self, auth_api):
        assert auth_api.session.put(f"{auth_api.base_url}/api/auth/me/", json={}).status_code == 405
