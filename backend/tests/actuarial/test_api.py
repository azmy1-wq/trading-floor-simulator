from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.actuarial import importer, risk_data

URL = "/api/v1/actuarial"
PROFILE = {
    "driver_age": 19,
    "bonus_malus": 100,
    "vehicle_age": 3,
    "vehicle_power": 6,
    "fuel": "Regular",
    "area": "D",
}
SignUp = Callable[..., dict[str, str]]


@pytest.fixture
def user(sign_up: SignUp) -> dict[str, str]:
    return sign_up("sami")


def post(client: TestClient, user: dict[str, str], path: str, body: Any) -> Any:
    answer = client.post(f"{URL}/{path}", json=body, headers=user)
    assert answer.status_code == 201, answer.text
    return answer.json()


def make_product(client: TestClient, user: dict[str, str], **terms: Any) -> Any:
    names = ["driver_age", "bonus_malus"]
    model = post(client, user, "models", {"name": "Drivers", "variables": names})
    return post(client, user, "products", {"name": "Basic", "model_id": model["id"], **terms})


def test_real_contracts_replace_invented_ones(
    session: Session, offline_insurance: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    pause = timedelta(minutes=30)
    assert importer.is_due(session, pause)
    assert importer.run(session, {})["source"] == "simulated"
    # Another failure changes nothing.
    assert importer.run(session, {}) == {"source": "kept"}
    assert importer.is_due(session, pause)
    monkeypatch.setattr(risk_data, "fetch", lambda: risk_data.simulate(3000))
    assert importer.run(session, {}) == {"source": "openml", "contracts": 3000}
    assert not importer.is_due(session, pause)


def test_nothing_is_priced_before_the_download(client: TestClient, user: dict[str, str]) -> None:
    overview = client.get(URL, headers=user).json()
    assert overview["data"] is None
    assert [triangle["name"] for triangle in overview["triangles"]] == ["Published example"]
    body = {"name": "Early", "variables": ["fuel"]}
    assert client.post(f"{URL}/models", json=body, headers=user).status_code == 409


@pytest.mark.usefixtures("contracts")
def test_from_the_model_to_the_margin(client: TestClient, user: dict[str, str]) -> None:
    product = make_product(client, user, deductible=200, coverage_limit=100_000)
    quote = post(client, user, "quotes", {"product_id": product["id"], "profile": PROFILE})
    price = quote["price"]
    assert 0 < price["claim_probability"] < 1
    assert price["premium"] - price["expected_claims"] == pytest.approx(
        price["safety"] + price["expenses"] + price["profit"]
    )
    assert {factor["name"] for factor in quote["factors"]} == {"driver_age", "bonus_malus"}
    assert all(factor["factor"] > 1 for factor in quote["factors"])

    url = f"{URL}/quotes/{quote['id']}/simulation"
    usual = client.get(url, params={"contracts": 1000}, headers=user).json()
    assert usual["premiums"] == pytest.approx(1000 * price["premium"], rel=1e-4)
    low = client.get(url, params={"contracts": 1000, "premium": 1}, headers=user).json()
    assert low["loss_probability"] == 1

    url = f"{URL}/products/{product['id']}/margins"
    rows = client.get(url, params={"variable": "area"}, headers=user).json()
    assert [row["label"] for row in rows] == ["A", "B", "C", "D", "E", "F"]


@pytest.mark.usefixtures("contracts")
def test_a_quote_keeps_its_terms(client: TestClient, user: dict[str, str]) -> None:
    product = make_product(client, user)
    quote = post(client, user, "quotes", {"product_id": product["id"], "profile": PROFILE})
    url = f"{URL}/quotes/{quote['id']}/simulation"
    before = client.get(url, headers=user).json()
    body = {**product, "deductible": 500, "coverage_limit": 5000}
    changed = client.put(f"{URL}/products/{product['id']}", json=body, headers=user)
    assert changed.json()["deductible"] == 500
    assert client.get(url, headers=user).json() == before
    assert client.get(URL, headers=user).json()["quotes"] == [quote]
    # The model is in use until the product is deleted, with its quotes.
    model = f"{URL}/models/{product['model_id']}"
    assert client.delete(model, headers=user).status_code == 409
    assert client.delete(f"{URL}/products/{product['id']}", headers=user).status_code == 204
    assert client.delete(model, headers=user).status_code == 204
    assert client.get(URL, headers=user).json()["quotes"] == []


@pytest.mark.usefixtures("contracts")
def test_wrong_values_are_refused(client: TestClient, user: dict[str, str]) -> None:
    product = make_product(client, user)
    for path, body in [
        ("models", {"name": "None", "variables": []}),
        ("models", {"name": "Unknown", "variables": ["salary"]}),
        ("products", {**product, "deductible": 500, "coverage_limit": 500}),
        ("products", {**product, "expenses": 0.9}),
        ("quotes", {"product_id": product["id"], "profile": {**PROFILE, "driver_age": 12}}),
        ("triangles", {"name": "Short", "first_year": 2020, "amounts": [[1, 2, 3], [1], [1]]}),
    ]:
        answer = client.post(f"{URL}/{path}", json=body, headers=user)
        assert answer.status_code == 422, (path, body)


@pytest.mark.usefixtures("contracts")
def test_everything_belongs_to_its_owner(
    client: TestClient, user: dict[str, str], sign_up: SignUp
) -> None:
    product = make_product(client, user)
    quote = post(client, user, "quotes", {"product_id": product["id"], "profile": PROFILE})
    amounts = [[100, 150, 160], [120, 180], [130]]
    body = {"name": "Mine", "first_year": 2023, "amounts": amounts}
    triangle = post(client, user, "triangles", body)
    assert triangle["reserve"]["reserves"][0] == 0
    assert triangle["reserve"]["error"] is None

    other = sign_up("leila")
    overview = client.get(URL, headers=other).json()
    assert [overview[kind] for kind in ("models", "products", "quotes")] == [[], [], []]
    assert len(overview["triangles"]) == 1
    for method, path in [
        ("DELETE", f"models/{product['model_id']}"),
        ("DELETE", f"products/{product['id']}"),
        ("GET", f"products/{product['id']}/margins?variable=fuel"),
        ("GET", f"quotes/{quote['id']}/simulation"),
        ("GET", f"triangles/{triangle['id']}"),
        ("DELETE", f"triangles/{triangle['id']}"),
        # The shared example.
        ("DELETE", f"triangles/{overview['triangles'][0]['id']}"),
    ]:
        assert client.request(method, f"{URL}/{path}", headers=other).status_code == 404, path
    borrowed = {"name": "Copy", "model_id": product["model_id"]}
    assert client.post(f"{URL}/products", json=borrowed, headers=other).status_code == 404
    shared = client.get(f"{URL}/triangles/{overview['triangles'][0]['id']}", headers=other).json()
    assert shared["reserve"]["total"] == pytest.approx(18_680_856, abs=1)
