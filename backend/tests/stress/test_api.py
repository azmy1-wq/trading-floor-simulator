from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.explanations.models import Explanation
from app.modules.ml import registry
from app.modules.stress import macro_data, macro_models

API = "/api/v1/stress"
SignUp = Callable[..., dict[str, str]]


@pytest.fixture
def user(sign_up: SignUp) -> dict[str, str]:
    return sign_up("sami")


def test_banks_of_both_categories_are_ready(client: TestClient, user: dict[str, str]) -> None:
    overview = client.get(API, headers=user).json()
    assert overview["model"] is None
    assert {bank["category"] for bank in overview["banks"]} == {"conventional", "non_conventional"}
    biat = overview["banks"][0]
    assert (biat["name"], biat["is_synthetic"], biat["fiscal_year"]) == ("BIAT", False, 2025)
    figures = biat["figures"]
    # As published: 15.81% and 10.50%.
    assert figures["total_capital"] / figures["risk_weighted_assets"] == pytest.approx(
        0.158, abs=5e-4
    )
    assert figures["tier1_capital"] / figures["risk_weighted_assets"] == pytest.approx(
        0.105, abs=5e-4
    )
    for bank in overview["banks"]:
        parts = ("gross_financing", "fixed_income", "equities", "liquid_assets")
        size = sum(bank["figures"][part] for part in parts) - bank["figures"]["provisions"]
        assert 0.85 < size / bank["figures"]["total_assets"] < 1.05, bank["name"]
        assert 0 <= bank["figures"]["tax_share"] < 0.5
        assert set(bank["estimated"]) <= set(bank["figures"])
        if bank["category"] == "non_conventional":
            assert sum(bank["financing_mix"].values()) == pytest.approx(1, abs=0.01)
    moving = {factor for item in overview["scenarios"] for factor in item["shocks"]}
    assert len(moving) == 7
    assert (
        client.post(
            f"{API}/tests", json={"bank_ids": [biat["id"]], "scenario_ids": [1]}, headers=user
        ).status_code
        == 409
    )


def everything(client: TestClient, user: dict[str, str]) -> dict[str, list[int]]:
    overview = client.get(API, headers=user).json()
    return {
        "bank_ids": [bank["id"] for bank in overview["banks"]],
        "scenario_ids": [scenario["id"] for scenario in overview["scenarios"]],
    }


def test_all_banks_under_all_scenarios(
    client: TestClient, session: Session, user: dict[str, str], model: None
) -> None:
    body = everything(client, user)
    answer = client.post(f"{API}/tests", json=body, headers=user)
    assert answer.status_code == 201, answer.text
    test = answer.json()
    assert len(test["runs"]) == len(body["bank_ids"]) * len(body["scenario_ids"])
    assert test["model"]["is_synthetic"] is True
    for run in test["runs"]:
        assert len(run["baseline"]) == len(run["stressed"]) == 4
        assert run["baseline"][0] == run["stressed"][0]
        for name, value in run["stressed"][3].items():
            effects = sum(part["effects"][name] for part in run["contributions"])
            assert effects == pytest.approx(value - run["baseline"][3][name], abs=1e-9)
        assert (run["breaking_point"] is not None and run["breaking_point"] <= 1) == (
            run["resilience_level"] == "below_minimum"
        )
    url = f"{API}/tests/{test['id']}"
    assert client.get(url, headers=user).json() == test
    listed = client.get(f"{API}/tests", headers=user).json()
    assert listed[0]["scenarios"][-1] == "Severe crisis"

    synthetic = [str(bank["id"]) for bank in test["bank_details"] if bank["is_synthetic"]]
    for first, second in (synthetic, ["conventional", "non_conventional"]):
        found = client.get(
            f"{url}/difference",
            params={"scenario": "Severe crisis", "first": first, "second": second},
            headers=user,
        ).json()
        assert sum(item["effect"] for item in found["effects"]) == pytest.approx(
            found["first_impact"] - found["second_impact"]
        )
    unknown = {"scenario": "Severe crisis", "first": "conventional", "second": "999"}
    assert client.get(f"{url}/difference", params=unknown, headers=user).status_code == 404

    explained = (
        select(func.count()).select_from(Explanation).where(Explanation.stress_run_id.is_not(None))
    )
    assert session.scalar(explained) == len(test["runs"])
    assert client.delete(url, headers=user).status_code == 204
    assert session.scalar(explained) == 0


def test_a_test_belongs_to_its_user(
    client: TestClient, sign_up: SignUp, user: dict[str, str], model: None
) -> None:
    test = client.post(f"{API}/tests", json=everything(client, user), headers=user).json()
    other = sign_up("lina")
    url = f"{API}/tests/{test['id']}"
    assert client.get(url, headers=other).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    assert client.get(f"{API}/tests", headers=other).json() == []


SCENARIO: dict[str, Any] = {
    "name": "My crisis",
    "shocks": {"gdp": [5, 0, 0], "income": [0, 0, 0]},
}


def test_users_write_their_own_scenarios(
    client: TestClient, sign_up: SignUp, user: dict[str, str], model: None
) -> None:
    url = f"{API}/scenarios"
    created = client.post(url, json=SCENARIO, headers=user).json()
    assert (created["origin"], created["is_public"]) == ("user", False)
    # A shock of size zero is left out.
    assert created["shocks"] == {"gdp": [5, 0, 0]}
    assert client.post(url, json=SCENARIO, headers=user).status_code == 409
    other = sign_up("lina")
    own = f"{url}/{created['id']}"
    assert client.put(own, json=SCENARIO, headers=other).status_code == 404
    body = {"bank_ids": [everything(client, user)["bank_ids"][0]], "scenario_ids": [created["id"]]}
    assert client.post(f"{API}/tests", json=body, headers=other).status_code == 422
    test = client.post(f"{API}/tests", json=body, headers=user).json()

    # The saved test keeps the scenario as it was.
    changed = {**SCENARIO, "shocks": {"gdp": [9, 0, 0]}}
    assert client.put(own, json=changed, headers=user).json()["shocks"] == {"gdp": [9, 0, 0]}
    assert client.delete(own, headers=user).status_code == 204
    kept = client.get(f"{API}/tests/{test['id']}", headers=user).json()
    assert kept["shocks"] == {"My crisis": {"gdp": [5, 0, 0]}}


@pytest.mark.parametrize(
    "change",
    [
        {"shocks": {}},
        {"shocks": {"gdp": [0, 0, 0]}},
        {"shocks": {"gdp": [5, 0]}},
        {"shocks": {"income": [-5, 0, 0]}},
        {"shocks": {"equity_market": [95, 0, 0]}},
        {"shocks": {"war": [5, 0, 0]}},
        {"name": "  "},
    ],
)
def test_impossible_scenarios_are_refused(
    client: TestClient, user: dict[str, str], change: dict[str, Any]
) -> None:
    answer = client.post(f"{API}/scenarios", json={**SCENARIO, **change}, headers=user)
    assert answer.status_code == 422


def test_only_administrators_change_shared_scenarios(
    client: TestClient, sign_up: SignUp, user: dict[str, str]
) -> None:
    shared = client.get(API, headers=user).json()["scenarios"][0]
    url = f"{API}/scenarios/{shared['id']}"
    public = {**SCENARIO, "is_public": True}
    assert client.post(f"{API}/scenarios", json=public, headers=user).status_code == 403
    assert client.put(url, json=SCENARIO, headers=user).status_code == 403
    assert client.delete(url, headers=user).status_code == 403

    admin = sign_up("boss", "administrator")
    assert client.put(url, json=SCENARIO, headers=admin).json()["name"] == "My crisis"
    seen = client.get(API, headers=user).json()["scenarios"][0]
    assert (seen["name"], seen["is_public"]) == ("My crisis", True)
    assert client.delete(url, headers=admin).status_code == 204
    actions = [entry["action"] for entry in client.get("/api/v1/audit", headers=admin).json()]
    assert actions[:2] == ["scenario.deleted", "scenario.updated"]


def test_shocks_from_past_crises(client: TestClient, user: dict[str, str], model: None) -> None:
    def generate(severity: str) -> dict[str, Any]:
        answer = client.get(
            f"{API}/scenarios/generated", params={"severity": severity}, headers=user
        )
        found: dict[str, Any] = answer.json()
        return found

    usual, rare = generate("10"), generate("100")
    assert rare["shocks"]["gdp"][0] > usual["shocks"]["gdp"][0] > 0
    assert rare["is_synthetic"] is True
    body = {"name": "From the past", "origin": "generated", "shocks": rare["shocks"]}
    created = client.post(f"{API}/scenarios", json=body, headers=user).json()
    assert created["origin"] == "generated"


def test_real_figures_replace_simulated_ones_and_never_the_reverse(
    session: Session, model: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    def version() -> tuple[int, bool]:
        found = registry.active_version(session, registry.BAD_LOANS)
        assert found is not None and found.dataset is not None
        return found.version, found.dataset.is_synthetic

    assert version() == (1, True)
    # Still offline: nothing changes.
    assert macro_models.update(session, retrain=False) is False
    series = macro_data.simulate()
    del series["npl"]["S00", 2024]
    with monkeypatch.context() as online:
        online.setattr(macro_data, "fetch", lambda client, last_year: series)
        assert macro_models.update(session, retrain=False) is True
    assert version() == (2, False)
    # Offline again, even with a request to train.
    assert macro_models.update(session, retrain=True) is False
    assert version() == (2, False)
