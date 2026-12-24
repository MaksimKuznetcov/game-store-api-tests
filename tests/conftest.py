from collections.abc import Generator
from typing import Any
import pytest
from faker import Faker

from clients.auth_client import AuthClient
from clients.games_client import GamesClient
from clients.orders_client import OrdersClient
from clients.wallet_client import WalletClient
from config import settings
from db.postgres_client import PostgresClient

fake = Faker()


@pytest.fixture(scope="session")
def db() -> Generator[PostgresClient, None, None]:
    client = PostgresClient()
    yield client
    client.close()


@pytest.fixture
def auth_client() -> AuthClient:
    return AuthClient()


@pytest.fixture
def games_client() -> GamesClient:
    return GamesClient()


@pytest.fixture(scope="session")
def admin_token() -> str:
    client = AuthClient()
    resp = client.login(settings.admin_username, settings.admin_password)
    assert resp.status_code == 200, f"Не удалось авторизоваться под admin: {resp.text}"
    return resp.json()["access_token"]


@pytest.fixture
def admin_games_client(admin_token: str) -> GamesClient:
    return GamesClient(token=admin_token)


@pytest.fixture
def user_factory(db: PostgresClient, auth_client: AuthClient) -> Generator[Any, None, None]:
    created_usernames: list[str] = []

    def _create_user(username: str | None = None, password: str = "TestPass123!") -> dict[str, Any]:
        uname = username or f"qa_{fake.user_name()}_{fake.random_int(1000, 9999)}"
        uname = uname[:50]
        reg_resp = auth_client.register({"username": uname, "password": password})
        assert reg_resp.status_code == 201, f"Ошибка регистрации {uname}: {reg_resp.text}"
        created_usernames.append(uname)

        login_resp = auth_client.login(uname, password)
        assert login_resp.status_code == 200, f"Ошибка входа {uname}: {login_resp.text}"
        token = login_resp.json()["access_token"]

        user_data = reg_resp.json()
        return {
            "id": user_data["id"],
            "username": uname,
            "password": password,
            "token": token,
            "auth_client": AuthClient(token=token),
            "games_client": GamesClient(token=token),
            "wallet_client": WalletClient(token=token),
            "orders_client": OrdersClient(token=token),
        }

    yield _create_user

    for uname in created_usernames:
        db.delete_user_cascade(uname)


@pytest.fixture
def game_factory(db: PostgresClient, admin_games_client: GamesClient) -> Generator[Any, None, None]:
    created_game_ids: list[int] = []

    def _create_game(
        title: str | None = None,
        genre: str = "RPG",
        platform: str = "PC",
        price: float = 1500.0,
        stock: int = 5,
    ) -> dict[str, Any]:
        game_title = title or f"Test Game {fake.word().capitalize()} {fake.random_int(1000, 99999)}"
        resp = admin_games_client.create_game(
            {
                "title": game_title,
                "genre": genre,
                "platform": platform,
                "price": price,
                "stock": stock,
            }
        )
        assert resp.status_code == 201, f"Ошибка создания игры: {resp.text}"
        game_data = resp.json()
        created_game_ids.append(game_data["id"])
        return game_data

    yield _create_game

    for game_id in created_game_ids:
        db.delete_game_cascade(game_id)
