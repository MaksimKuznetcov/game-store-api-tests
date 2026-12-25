from typing import Any
import allure
import pytest

from clients.orders_client import OrdersClient
from db.postgres_client import PostgresClient
from models.common import ErrorDetail, HTTPValidationError
from models.orders import OrderResponse


@allure.feature("Orders")
@allure.story("Purchase Game")
@pytest.mark.orders
class TestBuyGame:
    @pytest.mark.smoke
    def test_buy_game_without_promo_success_and_db_state(
        self, user_factory: Any, game_factory: Any, db: PostgresClient
    ) -> None:
        user = user_factory()
        game = game_factory(price=1200.0, stock=4)
        user["wallet_client"].topup({"amount": 2000.0})

        orders_client: OrdersClient = user["orders_client"]
        resp = orders_client.buy_game({"game_id": game["id"], "promo_code": None})
        assert resp.status_code == 201

        order = OrderResponse.model_validate(resp.json())
        assert order.game_id == game["id"]
        assert order.price_paid == 1200.0

        db_user = db.get_user_by_id(user["id"])
        db_game = db.get_game_by_id(game["id"])
        db_orders = db.get_orders_by_user(user["id"])

        assert db_user is not None and db_user["balance"] == 800.0
        assert db_game is not None and db_game["stock"] == 3
        assert len(db_orders) == 1
        assert db_orders[0]["activation_key"] == order.activation_key
        assert db_orders[0]["price_paid"] == 1200.0

    @pytest.mark.parametrize(
        "promo_input",
        [
            pytest.param("SALE20", id="uppercase_exact"),
            pytest.param("sale20", id="lowercase"),
            pytest.param("  sale20  ", id="with_leading_trailing_spaces"),
        ],
    )
    def test_buy_game_with_sale20_promo_ddt(
        self, user_factory: Any, game_factory: Any, db: PostgresClient, promo_input: str
    ) -> None:
        user = user_factory()
        game = game_factory(price=1000.0, stock=2)
        user["wallet_client"].topup({"amount": 1000.0})

        resp = user["orders_client"].buy_game(
            {"game_id": game["id"], "promo_code": promo_input}
        )
        assert resp.status_code == 201
        order = OrderResponse.model_validate(resp.json())
        assert order.price_paid == 800.0

        db_user = db.get_user_by_id(user["id"])
        db_game = db.get_game_by_id(game["id"])
        assert db_user is not None and db_user["balance"] == 200.0
        assert db_game is not None and db_game["stock"] == 1

    def test_buy_last_available_key_sets_stock_to_zero(
        self, user_factory: Any, game_factory: Any, db: PostgresClient
    ) -> None:
        user = user_factory()
        game = game_factory(price=500.0, stock=1)
        user["wallet_client"].topup({"amount": 500.0})

        resp = user["orders_client"].buy_game({"game_id": game["id"]})
        assert resp.status_code == 201

        db_game = db.get_game_by_id(game["id"])
        assert db_game is not None and db_game["stock"] == 0

    @pytest.mark.parametrize(
        ("price", "stock", "initial_balance", "promo_code", "expected_detail"),
        [
            pytest.param(500.0, 0, 1000.0, None, "Ключи для этой игры закончились", id="out_of_stock"),
            pytest.param(500.0, 5, 100.0, None, "Недостаточно средств на балансе", id="insufficient_funds"),
            pytest.param(1500.0, 5, 2000.0, "INVALID_CODE", "Недействительный промокод", id="invalid_promo"),
            pytest.param(1500.0, 5, 2000.0, "' OR '1'='1", "Недействительный промокод", id="sql_injection_promo"),
            pytest.param(
                999.99,
                5,
                2000.0,
                "SALE20",
                "Промокод SALE20 действует только на игры от 1000 руб.",
                id="promo_below_1000_threshold",
            ),
        ],
    )
    def test_buy_game_business_errors_preserve_db_state_ddt(
        self,
        user_factory: Any,
        game_factory: Any,
        db: PostgresClient,
        price: float,
        stock: int,
        initial_balance: float,
        promo_code: str | None,
        expected_detail: str,
    ) -> None:
        user = user_factory()
        game = game_factory(price=price, stock=stock)
        if initial_balance > 0:
            user["wallet_client"].topup({"amount": initial_balance})

        resp = user["orders_client"].buy_game(
            {"game_id": game["id"], "promo_code": promo_code}
        )
        assert resp.status_code == 400
        err = ErrorDetail.model_validate(resp.json())
        assert err.detail == expected_detail

        db_user = db.get_user_by_id(user["id"])
        db_game = db.get_game_by_id(game["id"])
        assert db_user is not None and db_user["balance"] == initial_balance
        assert db_game is not None and db_game["stock"] == stock
        assert db.get_orders_by_user(user["id"]) == []

    @pytest.mark.parametrize(
        "invalid_payload",
        [
            pytest.param({"game_id": "abc"}, id="game_id_string"),
            pytest.param({"game_id": None}, id="game_id_null"),
            pytest.param({}, id="missing_game_id"),
            pytest.param({"game_id": 1, "promo_code": 12345}, id="promo_int_instead_of_str"),
            pytest.param({"game_id": 1, "promo_code": ["SALE20"]}, id="promo_list_instead_of_str"),
        ],
    )
    def test_buy_game_validation_errors_ddt(
        self, user_factory: Any, invalid_payload: dict[str, Any]
    ) -> None:
        user = user_factory()
        resp = user["orders_client"].buy_game(invalid_payload)
        assert resp.status_code == 422
        HTTPValidationError.model_validate(resp.json())

    def test_buy_nonexistent_game(self, user_factory: Any) -> None:
        user = user_factory()
        resp = user["orders_client"].buy_game({"game_id": 999999})
        assert resp.status_code == 404
        err = ErrorDetail.model_validate(resp.json())
        assert err.detail == "Игра не найдена"

    def test_buy_game_unauthorized(self) -> None:
        client = OrdersClient()
        resp = client.buy_game({"game_id": 1})
        assert resp.status_code == 401


@allure.feature("Orders")
@allure.story("My Orders History")
@pytest.mark.orders
class TestMyOrders:
    def test_get_my_orders_and_user_isolation(
        self, user_factory: Any, game_factory: Any
    ) -> None:
        user_a = user_factory()
        user_b = user_factory()
        game = game_factory(price=400.0, stock=5)

        user_a["wallet_client"].topup({"amount": 1000.0})
        buy_1 = user_a["orders_client"].buy_game({"game_id": game["id"]})
        buy_2 = user_a["orders_client"].buy_game({"game_id": game["id"]})
        assert buy_1.status_code == 201 and buy_2.status_code == 201

        resp_a = user_a["orders_client"].get_my_orders()
        assert resp_a.status_code == 200
        orders_a = [OrderResponse.model_validate(item) for item in resp_a.json()]
        assert len(orders_a) == 2
        assert orders_a[0].activation_key != orders_a[1].activation_key

        resp_b = user_b["orders_client"].get_my_orders()
        assert resp_b.status_code == 200
        assert resp_b.json() == []

    def test_get_my_orders_unauthorized(self) -> None:
        client = OrdersClient()
        resp = client.get_my_orders()
        assert resp.status_code == 401
