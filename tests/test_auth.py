from datetime import datetime, timedelta, timezone
from typing import Any
import allure
from faker import Faker
from jose import jwt
import pytest

from clients.auth_client import AuthClient
from db.postgres_client import PostgresClient
from models.auth import TokenResponse, UserResponse
from models.common import ErrorDetail, HTTPValidationError

fake = Faker()


@allure.feature("Auth")
@allure.story("Registration")
@pytest.mark.auth
class TestRegistration:
    @pytest.mark.smoke
    def test_register_user_success_and_db_state(
        self, auth_client: AuthClient, db: PostgresClient
    ) -> None:
        username = f"qa_{fake.user_name()}_{fake.random_int(1000, 9999)}"[:50]
        password = "StrongPassword123!"

        try:
            resp = auth_client.register({"username": username, "password": password})
            assert resp.status_code == 201

            raw_json = resp.json()
            assert "password" not in raw_json
            assert "hashed_password" not in raw_json

            user = UserResponse.model_validate(raw_json)
            assert user.username == username
            assert user.balance == 0.0
            assert user.is_admin is False

            db_user = db.get_user_by_username(username)
            assert db_user is not None
            assert db_user["id"] == user.id
            assert db_user["balance"] == 0.0
            assert db_user["is_admin"] is False
            assert db_user["hashed_password"] != password
            assert db_user["hashed_password"].startswith("$2b$")
        finally:
            db.delete_user_cascade(username)

    @pytest.mark.parametrize(
        ("uname_len", "pass_len"),
        [
            pytest.param(3, 4, id="min_boundaries"),
            pytest.param(50, 100, id="max_boundaries"),
        ],
    )
    def test_register_boundary_lengths(
        self, auth_client: AuthClient, db: PostgresClient, uname_len: int, pass_len: int
    ) -> None:
        prefix = f"u{fake.random_int(10, 99)}"
        username = (prefix + "a" * uname_len)[:uname_len]
        password = "p" * pass_len

        try:
            resp = auth_client.register({"username": username, "password": password})
            assert resp.status_code == 201
            UserResponse.model_validate(resp.json())
        finally:
            db.delete_user_cascade(username)

    def test_register_duplicate_username(
        self, auth_client: AuthClient, db: PostgresClient, user_factory: Any
    ) -> None:
        created = user_factory()
        username = created["username"]

        resp = auth_client.register({"username": username, "password": "AnotherPassword123"})
        assert resp.status_code == 400
        err = ErrorDetail.model_validate(resp.json())
        assert err.detail == "Пользователь с таким именем уже существует"
        assert db.count_users_by_username(username) == 1

    @pytest.mark.parametrize(
        "payload",
        [
            pytest.param({"username": "ab", "password": "valid_password"}, id="username_too_short"),
            pytest.param({"username": "a" * 51, "password": "valid_password"}, id="username_too_long"),
            pytest.param({"username": "valid_user", "password": "123"}, id="password_too_short"),
            pytest.param({"username": "valid_user", "password": "p" * 101}, id="password_too_long"),
            pytest.param({"username": "", "password": ""}, id="empty_strings"),
            pytest.param({"username": "only_user"}, id="missing_password"),
            pytest.param({"password": "only_password"}, id="missing_username"),
            pytest.param({}, id="empty_json"),
            pytest.param({"username": None, "password": None}, id="null_values"),
            pytest.param({"username": 12345, "password": True}, id="invalid_types_int_bool"),
            pytest.param({"username": ["user"], "password": {"pass": 1}}, id="invalid_types_collections"),
        ],
    )
    def test_register_validation_errors_ddt(
        self, auth_client: AuthClient, payload: dict[str, Any]
    ) -> None:
        resp = auth_client.register(payload)
        assert resp.status_code == 422
        HTTPValidationError.model_validate(resp.json())

    @pytest.mark.parametrize(
        "special_username",
        [
            pytest.param("admin' OR '1'='1", id="sql_injection"),
            pytest.param("<script>alert(1)</script>", id="xss_payload"),
            pytest.param("user!@#$%^&*()", id="special_symbols"),
            pytest.param("   ", id="spaces_only"),
        ],
    )
    def test_register_special_chars_and_injections_safe(
        self, auth_client: AuthClient, db: PostgresClient, special_username: str
    ) -> None:
        suffix = str(fake.random_int(100, 999))
        username = f"{special_username}_{suffix}" if special_username.strip() else special_username

        try:
            resp = auth_client.register({"username": username, "password": "SafePassword123"})
            assert resp.status_code == 201
            assert db.get_user_by_username(username) is not None
        finally:
            db.delete_user_cascade(username)


@allure.feature("Auth")
@allure.story("Login & Profile")
@pytest.mark.auth
class TestLoginAndProfile:
    @pytest.mark.smoke
    def test_login_and_get_me_success(
        self, auth_client: AuthClient, db: PostgresClient, user_factory: Any
    ) -> None:
        created = user_factory()

        login_resp = auth_client.login(created["username"], created["password"])
        assert login_resp.status_code == 200
        token_body = TokenResponse.model_validate(login_resp.json())
        assert token_body.token_type == "bearer"
        assert len(token_body.access_token) > 20

        authed_client = AuthClient(token=token_body.access_token)
        me_resp = authed_client.me()
        assert me_resp.status_code == 200
        me_body = UserResponse.model_validate(me_resp.json())

        db_user = db.get_user_by_username(created["username"])
        assert db_user is not None
        assert me_body.id == db_user["id"]
        assert me_body.username == db_user["username"]
        assert me_body.balance == db_user["balance"]

    @pytest.mark.parametrize(
        ("username_type", "password"),
        [
            pytest.param("existing", "WrongPassword999!", id="wrong_password"),
            pytest.param("nonexistent", "AnyPassword123!", id="nonexistent_user"),
        ],
    )
    def test_login_invalid_credentials_ddt(
        self, auth_client: AuthClient, user_factory: Any, username_type: str, password: str
    ) -> None:
        created = user_factory()
        username = created["username"] if username_type == "existing" else f"ghost_{fake.uuid4()[:8]}"

        resp = auth_client.login(username, password)
        assert resp.status_code == 401
        err = ErrorDetail.model_validate(resp.json())
        assert err.detail == "Неверный логин или пароль"

    @pytest.mark.parametrize(
        "kwargs",
        [
            pytest.param({"json": {"username": "admin", "password": "admin123"}}, id="json_instead_of_form"),
            pytest.param({"data": {}}, id="empty_form_data"),
            pytest.param({"data": {"username": "admin"}}, id="missing_password_form"),
        ],
    )
    def test_login_malformed_request_ddt(
        self, auth_client: AuthClient, kwargs: dict[str, Any]
    ) -> None:
        resp = auth_client.login_raw(**kwargs)
        assert resp.status_code == 422

    def test_me_without_token(self, auth_client: AuthClient) -> None:
        resp = auth_client.me()
        assert resp.status_code == 401

    @pytest.mark.parametrize(
        "bad_token",
        [
            pytest.param("invalid.token.string", id="malformed_jwt"),
            pytest.param(
                jwt.encode(
                    {"sub": "admin", "exp": datetime.now(timezone.utc) + timedelta(minutes=10)},
                    "wrong-secret-key",
                    algorithm="HS256",
                ),
                id="wrong_signature",
            ),
            pytest.param(
                jwt.encode(
                    {"sub": "admin", "exp": datetime.now(timezone.utc) - timedelta(minutes=5)},
                    "super-secret-game-store-key-for-testing",
                    algorithm="HS256",
                ),
                id="expired_token",
            ),
        ],
    )
    def test_me_invalid_tokens_ddt(self, bad_token: str) -> None:
        client = AuthClient(token=bad_token)
        resp = client.me()
        assert resp.status_code == 401
        err = ErrorDetail.model_validate(resp.json())
        assert err.detail == "Не удалось проверить учетные данные"

    def test_me_when_user_deleted_from_db(
        self, db: PostgresClient, user_factory: Any
    ) -> None:
        created = user_factory()
        client = created["auth_client"]

        db.delete_user_cascade(created["username"])
        resp = client.me()
        assert resp.status_code == 401
