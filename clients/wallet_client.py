from typing import Any
import requests
from clients.base_client import BaseClient


class WalletClient(BaseClient):
    def topup(self, payload: dict[str, Any]) -> requests.Response:
        return self.post("/api/wallet/topup", json=payload)
