"""A user with a portfolio, on a market with two years of simulated prices."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.market import importer
from app.modules.market.models import Asset, LatestQuote
from app.modules.orders import service as orders
from tests.market.fake_sources import FakeSources


class Desk:
    """Shortcuts for the tests: set a price, trade, read the result."""

    def __init__(self, client: TestClient, session: Session, headers: dict[str, str]) -> None:
        self.client, self.session, self.headers = client, session, headers
        created = client.post("/api/v1/portfolios", json={"name": "Main"}, headers=headers)
        assert created.status_code == 201, created.text
        self.url = f"/api/v1/portfolios/{created.json()['id']}"

    def set_price(self, symbol: str, price: str) -> None:
        quote = self.session.scalars(
            select(LatestQuote)
            .join(Asset, Asset.id == LatestQuote.asset_id)
            .where(Asset.symbol == symbol)
        ).one()
        quote.price, quote.is_trading = Decimal(price), True
        self.session.commit()

    def order(self, side: str, quantity: str, symbol: str = "AAPL", **more: Any) -> dict[str, Any]:
        body = {
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "idempotency_key": str(uuid4()),
            **more,
        }
        answer = self.client.post(f"{self.url}/orders", json=body, headers=self.headers)
        assert answer.status_code == 201, answer.text
        return dict(answer.json())

    def get(self, path: str = "", **params: Any) -> Any:
        answer = self.client.get(self.url + path, params=params, headers=self.headers)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def step(self) -> None:
        """What the worker does after the market moved."""
        orders.process_market(self.session)


@pytest.fixture
def desk(
    client: TestClient,
    session: Session,
    sources: FakeSources,
    sign_up: Callable[..., dict[str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> Desk:
    sources.online = False
    monkeypatch.setattr(importer, "YEARS", 2)
    importer.run(session, {})
    desk = Desk(client, session, sign_up("sami"))
    desk.set_price("AAPL", "100")
    return desk
