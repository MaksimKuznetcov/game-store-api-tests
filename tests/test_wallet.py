from typing import Any
import allure
import pytest

from clients.wallet_client import WalletClient
from db.postgres_client import PostgresClient
from models.auth import UserResponse
from models.common import HTTPValidationError


@allure.feature("Wallet")
@allure.story("Top Up Balance")
@pytest.mark.wallet
class TestWalletTopUp:
    @pytest.mark.smoke
    @pytest.mark.parametrize(
        "amount",
        [
            pytest.param(0.01, id="min_boundary_0_01"),
            pytest.param(1500.50, id="regular_amount"),
            pytest.param(50000.0, id="max_boundary_50000"),
        ],
    )
    def test_topup_valid_amounts_ddt(
        self, user_factory: Any, db: PostgresClient, amount: float
    ) -> None:
        user = user_factory()
        wallet: WalletClient = user["wallet_client"]

        resp = wallet.topup({"amount": amount})
        assert resp.status_code == 200
        body = UserResponse.model_validate(resp.json())
        assert body.balance == amount

        db_user = db.get_user_by_id(user["id"])
        assert db_user is not None
        assert db_user["balance"] == amount

    def test_topup_cumulative_rounding(
        self, user_factory: Any, db: PostgresClient
    ) -> None:
        user = user_factory()
        wallet: WalletClient = user["wallet_client"]

        resp1 = wallet.topup({"amount": 100.15})
        assert resp1.status_code == 200

        resp2 = wallet.topup({"amount": 200.25})
        assert resp2.status_code == 200
        body2 = UserResponse.model_validate(resp2.json())
        assert body2.balance == 300.40

        db_user = db.get_user_by_id(user["id"])
        assert db_user is not None
        assert db_user["balance"] == 300.40

    @pytest.mark.parametrize(
        "invalid_payload",
        [
            pytest.param({"amount": 0}, id="zero_amount"),
            pytest.param({"amount": -500}, id="negative_amount"),
            pytest.param({"amount": 50000.01}, id="above_max_50000"),
            pytest.param({"amount": "тысяча"}, id="string_instead_of_float"),
            pytest.param({"amount": None}, id="null_amount"),
            pytest.param({"amount": True}, id="bool_instead_of_float"),
            pytest.param({}, id="empty_payload"),
        ],
    )
    def test_topup_invalid_amounts_and_types_ddt(
        self, user_factory: Any, db: PostgresClient, invalid_payload: dict[str, Any]
    ) -> None:
        user = user_factory()
        wallet: WalletClient = user["wallet_client"]

        resp = wallet.topup(invalid_payload)
        assert resp.status_code == 422
        HTTPValidationError.model_validate(resp.json())

        db_user = db.get_user_by_id(user["id"])
        assert db_user is not None
        assert db_user["balance"] == 0.0

    def test_topup_unauthorized(self) -> None:
        client = WalletClient()
        resp = client.topup({"amount": 1000})
        assert resp.status_code == 401
