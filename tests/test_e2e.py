from typing import Any
import allure
from faker import Faker
import pytest

from clients.auth_client import AuthClient
from clients.games_client import GamesClient
from clients.orders_client import OrdersClient
from clients.wallet_client import WalletClient
from db.postgres_client import PostgresClient
from models.auth import TokenResponse, UserResponse
from models.common import ErrorDetail
from models.games import GameResponse
from models.orders import OrderResponse

fake = Faker()


@allure.feature("End-to-End")
@allure.story("Full User & Admin Journeys")
@pytest.mark.e2e
class TestE2EFlows:
    def test_full_customer_purchase_flow(
        self, auth_client: AuthClient, games_client: GamesClient, db: PostgresClient
    ) -> None:
        username = f"e2e_buyer_{fake.random_int(10000, 99999)}"
        password = "BuyerPassword123!"

        try:
            reg_resp = auth_client.register({"username": username, "password": password})
            assert reg_resp.status_code == 201
            user = UserResponse.model_validate(reg_resp.json())

            login_resp = auth_client.login(username, password)
            assert login_resp.status_code == 200
            token = TokenResponse.model_validate(login_resp.json()).access_token

            wallet_client = WalletClient(token=token)
            orders_client = OrdersClient(token=token)

            topup_resp = wallet_client.topup({"amount": 2000.0})
            assert topup_resp.status_code == 200
            assert db.get_user_by_id(user.id)["balance"] == 2000.0  # type: ignore[index]

            search_resp = games_client.get_games(search="Cyberpunk 2077")
            assert search_resp.status_code == 200
            target_game = GameResponse.model_validate(search_resp.json()[0])
            initial_stock = target_game.stock
            assert initial_stock > 0

            buy_resp = orders_client.buy_game(
                {"game_id": target_game.id, "promo_code": "SALE20"}
            )
            assert buy_resp.status_code == 201
            order = OrderResponse.model_validate(buy_resp.json())
            expected_price = round(target_game.price * 0.8, 2)
            expected_balance = round(2000.0 - expected_price, 2)

            assert order.price_paid == expected_price

            db_user = db.get_user_by_id(user.id)
            db_game = db.get_game_by_id(target_game.id)
            assert db_user is not None and db_user["balance"] == expected_balance
            assert db_game is not None and db_game["stock"] == initial_stock - 1

            my_orders_resp = orders_client.get_my_orders()
            assert my_orders_resp.status_code == 200
            my_orders = [OrderResponse.model_validate(o) for o in my_orders_resp.json()]
            assert len(my_orders) == 1
            assert my_orders[0].activation_key == order.activation_key
        finally:
            db.delete_user_cascade(username)

    def test_admin_adds_single_key_game_and_buyer_depletes_stock(
        self,
        admin_games_client: GamesClient,
        user_factory: Any,
        db: PostgresClient,
    ) -> None:
        title = f"Limited Edition {fake.random_int(10000, 99999)}"
        created_game_id: int | None = None

        try:
            create_resp = admin_games_client.create_game(
                {
                    "title": title,
                    "genre": "RPG",
                    "platform": "PC",
                    "price": 1200.0,
                    "stock": 1,
                }
            )
            assert create_resp.status_code == 201
            game = GameResponse.model_validate(create_resp.json())
            created_game_id = game.id

            buyer = user_factory()
            buyer["wallet_client"].topup({"amount": 3000.0})

            first_buy = buyer["orders_client"].buy_game({"game_id": game.id})
            assert first_buy.status_code == 201

            db_game = db.get_game_by_id(game.id)
            assert db_game is not None and db_game["stock"] == 0

            second_buy = buyer["orders_client"].buy_game({"game_id": game.id})
            assert second_buy.status_code == 400
            err = ErrorDetail.model_validate(second_buy.json())
            assert err.detail == "Ключи для этой игры закончились"
        finally:
            if created_game_id is not None:
                db.delete_game_cascade(created_game_id)
