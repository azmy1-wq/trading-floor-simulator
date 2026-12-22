from collections.abc import Callable
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.modules.analysis.ratios import company_ratios
from app.modules.market.schemas import AccountsRead
from tests.market.fake_sources import FakeSources


def accounts(year: int, **changes: float | None) -> AccountsRead:
    figures: dict[str, float | None] = {
        "revenue": 1000,
        "net_income": 100,
        "total_assets": 2000,
        "total_debt": 300,
        "equity": 500,
        "shares": 50,
        "eps": 2,
    }
    return AccountsRead(
        period_end=date(year, 12, 31),
        published_at=date(year + 1, 3, 31),
        source="test",
        **{**figures, **changes},
    )


def test_ratios_calculated_by_hand() -> None:
    ratios = company_ratios(30, [accounts(2025), accounts(2024, revenue=800)])
    assert ratios is not None
    assert ratios.price_earnings == 15  # 30 / 2
    assert ratios.price_book == 3  # 30 x 50 / 500
    assert ratios.return_on_equity == 0.2
    assert ratios.debt_to_equity == 0.6
    assert ratios.net_margin == 0.1
    assert ratios.revenue_growth == pytest.approx(0.25)


def test_meaningless_ratios_are_left_out() -> None:
    assert company_ratios(30, []) is None
    ratios = company_ratios(30, [accounts(2025, eps=-1, equity=-10, shares=None)])
    assert ratios is not None
    assert (ratios.price_earnings, ratios.price_book, ratios.return_on_equity) == (None, None, None)
    assert ratios.revenue_growth is None


def test_analysis_of_an_asset(
    client: TestClient, market: FakeSources, sign_up: Callable[..., dict[str, str]]
) -> None:
    user = sign_up("sami")
    url = "/api/v1/market/assets/AAPL"
    answer = client.get(f"{url}/analysis?days=30", headers=user).json()
    bars = client.get(f"{url}/bars?days=30", headers=user).json()
    assert [point["date"] for point in answer["points"]] == [bar["date"] for bar in bars]
    # One year is published here, with a revenue only. The next one is still unknown.
    assert answer["ratios"]["revenue_growth"] is None
    assert answer["ratios"]["price_earnings"] is None
    assert client.get("/api/v1/market/assets/NOPE/analysis", headers=user).status_code == 404
