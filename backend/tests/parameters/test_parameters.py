from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.parameters import service


def test_defaults_are_available(client: TestClient) -> None:
    parameters = {p["key"]: p["value"] for p in client.get("/api/v1/parameters").json()}
    assert parameters["trading.initial_cash"] == "100000.00"
    assert parameters["stress.min_cet1_ratio"] == "0.045"


def test_unknown_parameter_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/parameters/unknown")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_decimal_values_stay_exact(session: Session) -> None:
    assert service.get_decimal(session, "trading.commission_rate") == Decimal("0.0010")
    with pytest.raises(NotFoundError):
        service.get_decimal(session, "unknown")
