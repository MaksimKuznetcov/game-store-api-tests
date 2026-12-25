import allure
import pytest
from clients.auth_client import AuthClient
from models.common import HealthResponse


@allure.feature("System")
@allure.story("Healthcheck")
@pytest.mark.smoke
def test_health_check(auth_client: AuthClient) -> None:
    resp = auth_client.health()
    assert resp.status_code == 200
    body = HealthResponse.model_validate(resp.json())
    assert body.status == "ok"
