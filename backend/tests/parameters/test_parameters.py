from collections.abc import Callable
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.parameters import service

SignUp = Callable[..., dict[str, str]]


def test_defaults_are_available(client: TestClient, sign_up: SignUp) -> None:
    answer = client.get("/api/v1/parameters", headers=sign_up("reader"))
    parameters = {p["key"]: p["value"] for p in answer.json()}
    assert parameters["trading.initial_cash"] == "100000.00"
    assert parameters["stress.min_cet1_ratio"] == "0.045"


def test_unknown_parameter_returns_404(client: TestClient, sign_up: SignUp) -> None:
    response = client.get("/api/v1/parameters/unknown", headers=sign_up("reader"))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_decimal_values_stay_exact(session: Session) -> None:
    assert service.get_decimal(session, "trading.commission_rate") == Decimal("0.0010")
    with pytest.raises(NotFoundError):
        service.get_decimal(session, "unknown")


def test_only_administrators_change_parameters(client: TestClient, sign_up: SignUp) -> None:
    url = "/api/v1/parameters/trading.commission_rate"
    assert client.put(url, json={"value": "0.002"}, headers=sign_up("trader")).status_code == 403
    admin = sign_up("boss", "administrator")
    assert client.put(url, json={"value": "1.5"}, headers=admin).status_code == 422
    changed = client.put(url, json={"value": "0.00250"}, headers=admin)
    assert changed.json()["value"] == "0.00250"
    entry = client.get("/api/v1/audit", headers=admin).json()[0]
    assert (entry["username"], entry["action"]) == ("boss", "parameter.updated")
    assert entry["before_data"] == {"trading.commission_rate": "0.0010"}
