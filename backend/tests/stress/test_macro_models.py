from itertools import pairwise
from typing import Any

import httpx
import numpy as np
import pytest

from app.modules.stress import macro_data, macro_models


def test_the_model_finds_the_rule_of_the_simulated_countries() -> None:
    result = macro_models.learn(macro_data.to_panel(macro_data.simulate()))
    weights = result["settings"]["weights"]
    assert weights["gdp"] == pytest.approx(3.5, abs=0.5)
    assert weights["unemployment"] == pytest.approx(5, abs=1.5)
    assert weights["interest_rate"] == pytest.approx(2, abs=1)
    assert 0.8 <= result["settings"]["persistence"] <= 1
    scores = result["metrics"]["scores"]
    assert scores["linear"]["error"] < scores["no_change"]["error"]
    assert scores["no_change"]["r2"] == 0
    periods = result["metrics"]["periods"]
    assert len(periods) == macro_models.FOLDS
    assert all(before["end"] < after["start"] for before, after in pairwise(periods))
    assert result["importance"][0]["name"] == "gdp"
    assert all(item["loss"] > 0 for item in result["importance"][:3])
    crises = result["metrics"]["crises"]
    assert crises["10"]["npl_rise"] < crises["20"]["npl_rise"] < crises["100"]["npl_rise"]


def test_only_complete_years_are_kept() -> None:
    growth = {("TUN", year): 3.0 for year in range(2010, 2016)} | {("TUN", 2016): -1.0}
    panel = macro_data.to_panel(
        {
            "npl": {("TUN", 2014): 10.0, ("TUN", 2015): 12.0, ("TUN", 2016): 15.0},
            "growth": growth,
            "unemployment": {("TUN", 2015): 15.0, ("TUN", 2016): 16.5},
            "rate": {("TUN", 2015): 7.0, ("TUN", 2016): 8.0},
        }
    )
    assert (panel.countries, panel.years.tolist()) == (["TUN"], [2016])
    before = np.log(12 / 88)
    # Growth 4 points under the usual 3%, unemployment +1.5 points, rate +1 point.
    assert panel.values[0] == pytest.approx([0.04, 0.015, 0.01, -before])
    assert panel.target[0] == pytest.approx(np.log(15 / 85) - before)


def answer(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/country"):
        items: Any = [{"id": "TUN", "region": {"id": "MEA"}}, {"id": "ARB", "region": {"id": "NA"}}]
    else:
        items = [
            {"countryiso3code": "TUN", "date": "2020", "value": 12.5},
            {"countryiso3code": "TUN", "date": "2021", "value": None},
            {"countryiso3code": "ARB", "date": "2020", "value": 9},
        ]
    return httpx.Response(200, json=[{"pages": 1}, items])


def test_world_bank_answers_are_read_without_groups_of_countries() -> None:
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        series = macro_data.fetch(client, 2026)
    assert series == dict.fromkeys(macro_data.SERIES, {("TUN", 2020): 12.5})


@pytest.mark.parametrize("bad", [{"message": "error"}, [{"message": "x"}], [{"pages": 2}, []]])
def test_unexpected_answers_are_refused(bad: Any) -> None:
    with pytest.raises(ValueError):
        macro_data.parse(bad)
