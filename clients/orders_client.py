from typing import Any
import requests
from clients.base_client import BaseClient


class OrdersClient(BaseClient):
    def buy_game(self, payload: dict[str, Any]) -> requests.Response:
        return self.post("/api/orders/buy", json=payload)

    def get_my_orders(self) -> requests.Response:
        return self.get("/api/orders/my")
