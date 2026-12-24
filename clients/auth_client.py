from typing import Any
import requests
from clients.base_client import BaseClient


class AuthClient(BaseClient):
    def health(self) -> requests.Response:
        return self.get("/health")

    def register(self, payload: dict[str, Any]) -> requests.Response:
        return self.post("/api/auth/register", json=payload)

    def login(self, username: str | None = None, password: str | None = None) -> requests.Response:
        data: dict[str, str] = {}
        if username is not None:
            data["username"] = username
        if password is not None:
            data["password"] = password
        return self.post("/api/auth/login", data=data)

    def login_raw(self, **kwargs: Any) -> requests.Response:
        return self.post("/api/auth/login", **kwargs)

    def me(self) -> requests.Response:
        return self.get("/api/auth/me")
