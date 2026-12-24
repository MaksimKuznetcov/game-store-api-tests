import json
from typing import Any
import allure
import requests
from config import settings


class BaseClient:
    def __init__(self, base_url: str = settings.base_url, token: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        if token:
            self.set_token(token)

    def set_token(self, token: str) -> None:
        self.session.headers.update({"Authorization": f"Bearer {token}"})

    def clear_token(self) -> None:
        self.session.headers.pop("Authorization", None)

    def request(self, method: str, endpoint: str, **kwargs: Any) -> requests.Response:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        step_title = f"{method.upper()} {endpoint}"

        with allure.step(step_title):
            self._attach_request(method, url, kwargs)
            response = self.session.request(method=method, url=url, **kwargs)
            self._attach_response(response)
            return response

    def get(self, endpoint: str, **kwargs: Any) -> requests.Response:
        return self.request("GET", endpoint, **kwargs)

    def post(self, endpoint: str, **kwargs: Any) -> requests.Response:
        return self.request("POST", endpoint, **kwargs)

    def _attach_request(self, method: str, url: str, kwargs: dict[str, Any]) -> None:
        payload: dict[str, Any] = {"method": method.upper(), "url": url}
        if "params" in kwargs and kwargs["params"] is not None:
            payload["params"] = kwargs["params"]
        if "json" in kwargs and kwargs["json"] is not None:
            payload["json"] = kwargs["json"]
        if "data" in kwargs and kwargs["data"] is not None:
            payload["data"] = kwargs["data"]

        allure.attach(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            name="Request",
            attachment_type=allure.attachment_type.JSON,
        )

    def _attach_response(self, response: requests.Response) -> None:
        try:
            body: Any = response.json()
            formatted = json.dumps(body, ensure_ascii=False, indent=2)
            attachment_type = allure.attachment_type.JSON
        except ValueError:
            formatted = response.text
            attachment_type = allure.attachment_type.TEXT

        allure.attach(
            f"Status: {response.status_code}\n\n{formatted}",
            name=f"Response ({response.status_code})",
            attachment_type=attachment_type,
        )
