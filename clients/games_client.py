from typing import Any
import requests
from clients.base_client import BaseClient


class GamesClient(BaseClient):
    def get_games(
        self,
        genre: str | None = None,
        platform: str | None = None,
        search: str | None = None,
    ) -> requests.Response:
        params: dict[str, str] = {}
        if genre is not None:
            params["genre"] = genre
        if platform is not None:
            params["platform"] = platform
        if search is not None:
            params["search"] = search
        return self.get("/api/games", params=params or None)

    def create_game(self, payload: dict[str, Any]) -> requests.Response:
        return self.post("/api/games", json=payload)
