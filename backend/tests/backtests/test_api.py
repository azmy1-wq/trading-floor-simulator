from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.backtests.models import BacktestResult
from app.modules.market.models import MarketClock, PriceBar
from app.modules.parameters.models import SystemParameter
from tests.orders.conftest import Desk, desk

__all__ = ["desk"]
URL = "/api/v1/backtests"
ALL = [
    {"type": "buy_and_hold"},
    {"type": "average_crossover", "short": 10, "long": 40},
    {"type": "rsi_reversion"},
    {"type": "momentum", "lookback": 60},
]


@pytest.fixture
def body(desk: Desk) -> dict[str, Any]:
    today = desk.session.get_one(MarketClock, 1).market_date
    return {
        "symbol": "AAPL",
        "start": (today - timedelta(days=180)).isoformat(),
        "end": (today - timedelta(days=1)).isoformat(),
        "initial_cash": "10000",
        "strategies": ALL,
    }


def test_four_strategies_on_the_same_days_and_costs(desk: Desk, body: dict[str, Any]) -> None:
    answer = desk.client.post(URL, json=body, headers=desk.headers)
    assert answer.status_code == 201, answer.text
    data = answer.json()
    assert [item["strategy"] for item in data["results"]] == [
        {"type": "buy_and_hold"},
        {"type": "average_crossover", "short": 10, "long": 40},
        {"type": "rsi_reversion", "period": 14, "buy_below": 30, "sell_above": 70},
        {"type": "momentum", "lookback": 60},
    ]
    assert data["costs"] == {"commission": 0.001, "half_spread": 0.0005, "slippage": 0.0005}
    assert data["risk_free_rate"] > 0
    for item in data["results"]:
        assert len(item["values"]) == len(data["dates"]) > 100
        assert item["metrics"]["final_value"] == item["values"][-1]


def test_a_saved_test_reopens_unchanged(desk: Desk, body: dict[str, Any]) -> None:
    created = desk.client.post(URL, json=body, headers=desk.headers).json()
    # Neither new costs nor corrected prices alter a finished test.
    desk.session.execute(
        update(SystemParameter)
        .where(SystemParameter.key == "trading.commission_rate")
        .values(value="0.05")
    )
    desk.session.execute(update(PriceBar).values(close=PriceBar.close * 2))
    desk.session.commit()
    url = f"{URL}/{created['id']}"
    assert desk.client.get(url, headers=desk.headers).json() == created
    (summary,) = desk.client.get(URL, headers=desk.headers).json()
    assert summary["strategies"] == [item["type"] for item in ALL]
    assert desk.client.delete(url, headers=desk.headers).status_code == 204
    assert desk.client.get(url, headers=desk.headers).status_code == 404
    assert desk.session.scalar(select(func.count()).select_from(BacktestResult)) == 0


def test_tests_are_private(
    desk: Desk, body: dict[str, Any], sign_up: Callable[..., dict[str, str]]
) -> None:
    created = desk.client.post(URL, json=body, headers=desk.headers).json()
    other = sign_up("lina", "administrator")
    url = f"{URL}/{created['id']}"
    assert desk.client.get(url, headers=other).status_code == 404
    assert desk.client.delete(url, headers=other).status_code == 404
    assert desk.client.get(URL, headers=other).json() == []


def test_refused_requests_say_why(desk: Desk, body: dict[str, Any], session: Session) -> None:
    def refuse(status: int = 422, **changes: Any) -> str:
        answer = desk.client.post(URL, json={**body, **changes}, headers=desk.headers)
        assert answer.status_code == status, answer.text
        return str(answer.json()["error"]["message"])

    today = session.get_one(MarketClock, 1).market_date
    assert "before the market date" in refuse(end=today.isoformat())
    first = session.scalar(select(func.min(PriceBar.bar_date)))
    assert isinstance(first, date)
    assert "61 days of prices before the start" in refuse(start=first.isoformat())
    assert "at least 30" in refuse(start=body["end"])
    assert "Bonds" in refuse(symbol="BOND2036")
    assert "Unknown asset" in refuse(404, symbol="NOPE")
    refuse(strategies=[ALL[0], ALL[0]])
    refuse(strategies=[{"type": "average_crossover", "short": 50, "long": 20}])
    refuse(strategies=[])
