from typing import Any
import allure
from faker import Faker
import pytest

from clients.games_client import GamesClient
from db.postgres_client import PostgresClient
from models.common import ErrorDetail, HTTPValidationError
from models.games import GameResponse

fake = Faker()


@allure.feature("Games Catalog")
@allure.story("Search & Filtering")
@pytest.mark.games
class TestGamesCatalog:
    @pytest.mark.smoke
    def test_get_all_games_matches_db(
        self, games_client: GamesClient, db: PostgresClient
    ) -> None:
        resp = games_client.get_games()
        assert resp.status_code == 200
        api_games = [GameResponse.model_validate(item) for item in resp.json()]
        db_games = db.get_all_games()

        assert len(api_games) == len(db_games)
        assert {g.title for g in api_games} == {g["title"] for g in db_games}

    @pytest.mark.parametrize(
        ("genre", "platform", "search"),
        [
            pytest.param("RPG", None, None, id="filter_by_genre"),
            pytest.param(None, "PS5", None, id="filter_by_platform"),
            pytest.param(None, None, "witcher", id="search_case_insensitive"),
            pytest.param(None, None, "Cyber", id="search_partial"),
            pytest.param("RPG", "PC", "2077", id="combined_filters"),
        ],
    )
    def test_filter_games_ddt(
        self,
        games_client: GamesClient,
        genre: str | None,
        platform: str | None,
        search: str | None,
    ) -> None:
        resp = games_client.get_games(genre=genre, platform=platform, search=search)
        assert resp.status_code == 200
        games = [GameResponse.model_validate(item) for item in resp.json()]
        assert len(games) >= 1

        for game in games:
            if genre:
                assert game.genre == genre
            if platform:
                assert game.platform == platform
            if search:
                assert search.lower() in game.title.lower()

    @pytest.mark.parametrize(
        "special_query",
        [
            pytest.param("%", id="sql_wildcard_percent"),
            pytest.param("_", id="sql_wildcard_underscore"),
            pytest.param("' OR 1=1 --", id="sql_injection"),
            pytest.param("<script>", id="xss_string"),
            pytest.param("NonExistentGame12345", id="no_matches"),
        ],
    )
    def test_search_special_chars_and_empty_result_ddt(
        self, games_client: GamesClient, special_query: str
    ) -> None:
        resp = games_client.get_games(search=special_query)
        assert resp.status_code == 200
        items = resp.json()
        assert isinstance(items, list)
        if special_query in {"' OR 1=1 --", "<script>", "NonExistentGame12345"}:
            assert items == []


@allure.feature("Games Catalog")
@allure.story("Admin Game Creation")
@pytest.mark.games
class TestCreateGameAdmin:
    def test_admin_create_game_success_and_db_state(
        self, admin_games_client: GamesClient, db: PostgresClient
    ) -> None:
        title = f"Admin Game {fake.word().capitalize()} {fake.random_int(1000, 99999)}"
        payload = {
            "title": title,
            "genre": "Action",
            "platform": "PS5",
            "price": 2490.0,
            "stock": 7,
        }

        created_id: int | None = None
        try:
            resp = admin_games_client.create_game(payload)
            assert resp.status_code == 201
            game = GameResponse.model_validate(resp.json())
            created_id = game.id

            assert game.title == title
            assert game.genre == "Action"
            assert game.platform == "PS5"
            assert game.price == 2490.0
            assert game.stock == 7

            db_game = db.get_game_by_id(game.id)
            assert db_game is not None
            assert db_game["title"] == title
            assert db_game["price"] == 2490.0
            assert db_game["stock"] == 7
        finally:
            if created_id is not None:
                db.delete_game_cascade(created_id)

    def test_admin_create_game_defaults_and_zero_stock(
        self, admin_games_client: GamesClient, db: PostgresClient
    ) -> None:
        title = f"Zero Stock Game {fake.random_int(1000, 99999)}"
        payload = {"title": title, "genre": "Indie", "price": 599.0, "stock": 0}

        created_id: int | None = None
        try:
            resp = admin_games_client.create_game(payload)
            assert resp.status_code == 201
            game = GameResponse.model_validate(resp.json())
            created_id = game.id

            assert game.platform == "PC"
            assert game.stock == 0
        finally:
            if created_id is not None:
                db.delete_game_cascade(created_id)

    def test_regular_user_cannot_create_game(
        self, user_factory: Any, db: PostgresClient
    ) -> None:
        user = user_factory()
        title = f"Forbidden Game {fake.random_int(1000, 99999)}"
        resp = user["games_client"].create_game(
            {"title": title, "genre": "RPG", "price": 1000.0, "stock": 5}
        )
        assert resp.status_code == 403
        err = ErrorDetail.model_validate(resp.json())
        assert err.detail == "Недостаточно прав (требуются права администратора)"
        assert db.get_game_by_title(title) is None

    def test_unauthorized_cannot_create_game(self, games_client: GamesClient) -> None:
        resp = games_client.create_game(
            {"title": "Unauth Game", "genre": "RPG", "price": 1000.0, "stock": 5}
        )
        assert resp.status_code == 401

    def test_create_duplicate_game_title(
        self, admin_games_client: GamesClient, game_factory: Any
    ) -> None:
        existing = game_factory()
        resp = admin_games_client.create_game(
            {"title": existing["title"], "genre": "Action", "price": 1200.0, "stock": 3}
        )
        assert resp.status_code == 400
        err = ErrorDetail.model_validate(resp.json())
        assert err.detail == "Игра с таким названием уже существует"

    @pytest.mark.parametrize(
        "invalid_payload",
        [
            pytest.param({"title": "A", "genre": "RPG", "price": 500}, id="title_too_short"),
            pytest.param({"title": "A" * 101, "genre": "RPG", "price": 500}, id="title_too_long"),
            pytest.param({"title": "Valid Title", "genre": "R", "price": 500}, id="genre_too_short"),
            pytest.param({"title": "Valid Title", "genre": "G" * 51, "price": 500}, id="genre_too_long"),
            pytest.param(
                {"title": "Valid Title", "genre": "RPG", "platform": "P" * 31, "price": 500},
                id="platform_too_long",
            ),
            pytest.param({"title": "Valid Title", "genre": "RPG", "price": 0}, id="price_zero"),
            pytest.param({"title": "Valid Title", "genre": "RPG", "price": -100}, id="price_negative"),
            pytest.param(
                {"title": "Valid Title", "genre": "RPG", "price": 500, "stock": -1},
                id="stock_negative",
            ),
            pytest.param(
                {"title": 12345, "genre": 999, "price": 500},
                id="wrong_types_numbers_instead_of_strings",
            ),
            pytest.param(
                {"title": "Valid Title", "genre": "RPG", "price": "free", "stock": "many"},
                id="wrong_types_strings_instead_of_numbers",
            ),
            pytest.param(
                {"title": "Valid Title", "genre": "RPG", "price": 500, "stock": 5.5},
                id="float_stock",
            ),
        ],
    )
    def test_create_game_validation_errors_ddt(
        self, admin_games_client: GamesClient, invalid_payload: dict[str, Any]
    ) -> None:
        resp = admin_games_client.create_game(invalid_payload)
        assert resp.status_code == 422
        HTTPValidationError.model_validate(resp.json())
