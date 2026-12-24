import re
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cli import make_admin
from app.core.errors import NotFoundError
from app.core.permissions import Permission as Code
from app.main import create_app
from app.modules.users.models import Permission, User

SignUp = Callable[..., dict[str, str]]
API = "/api/v1"
PORTFOLIO = f"{API}/portfolios/{{portfolio_id}}"
PUBLIC = {
    ("GET", f"{API}/health/live"),
    ("GET", f"{API}/health/ready"),
    ("POST", f"{API}/auth/register"),
    ("POST", f"{API}/auth/sign-in"),
    ("POST", f"{API}/auth/refresh"),
    ("POST", f"{API}/auth/sign-out"),
    ("POST", f"{API}/auth/password/forgot"),
    ("POST", f"{API}/auth/password/reset"),
    ("GET", f"{API}/public/market"),
    ("GET", f"{API}/public/market/{{symbol}}/bars"),
}
# Open to every signed-in user. Any other address must refuse a basic account.
PERSONAL = {
    ("GET", f"{API}/users/me"),
    ("PUT", f"{API}/users/me"),
    ("PUT", f"{API}/auth/password"),
    ("GET", f"{API}/parameters"),
    ("GET", f"{API}/parameters/{{key}}"),
    ("GET", f"{API}/market"),
    ("GET", f"{API}/market/economy"),
    ("GET", f"{API}/market/assets/{{symbol}}"),
    ("GET", f"{API}/market/assets/{{symbol}}/bars"),
    ("GET", f"{API}/market/assets/{{symbol}}/intraday"),
    ("GET", f"{API}/market/assets/{{symbol}}/book"),
    ("GET", f"{API}/news"),
    ("GET", f"{API}/onboarding"),
    ("POST", f"{API}/onboarding"),
    ("GET", f"{API}/guide"),
    ("PUT", f"{API}/guide"),
    ("POST", f"{API}/guide/medals/{{mission}}"),
    ("GET", f"{API}/watchlist"),
    ("PUT", f"{API}/watchlist/{{symbol}}"),
    ("DELETE", f"{API}/watchlist/{{symbol}}"),
    ("GET", f"{API}/activity"),
    ("POST", f"{API}/activity/seen"),
    ("GET", f"{API}/users/me/dashboard"),
    ("PUT", f"{API}/users/me/dashboard"),
    ("GET", f"{API}/market/assets/{{symbol}}/analysis"),
    ("GET", f"{API}/backtests"),
    ("POST", f"{API}/backtests"),
    ("GET", f"{API}/backtests/{{backtest_id}}"),
    ("DELETE", f"{API}/backtests/{{backtest_id}}"),
    ("GET", f"{API}/predictions"),
    ("GET", f"{API}/predictions/{{symbol}}"),
    ("GET", f"{API}/anomalies"),
    ("GET", f"{API}/news/tones"),
    ("GET", f"{API}/models"),
    # Stress tests and private scenarios belong to the caller. The service protects shared ones.
    ("GET", f"{API}/stress"),
    ("POST", f"{API}/stress/scenarios"),
    ("GET", f"{API}/stress/scenarios/generated"),
    ("PUT", f"{API}/stress/scenarios/{{scenario_id}}"),
    ("DELETE", f"{API}/stress/scenarios/{{scenario_id}}"),
    ("GET", f"{API}/stress/tests"),
    ("POST", f"{API}/stress/tests"),
    ("GET", f"{API}/stress/tests/{{test_id}}"),
    ("DELETE", f"{API}/stress/tests/{{test_id}}"),
    ("GET", f"{API}/stress/tests/{{test_id}}/difference"),
    # Insurance: the service only reaches what the caller made, and the shared example.
    ("GET", f"{API}/actuarial"),
    ("POST", f"{API}/actuarial/models"),
    ("DELETE", f"{API}/actuarial/models/{{model_id}}"),
    ("POST", f"{API}/actuarial/products"),
    ("PUT", f"{API}/actuarial/products/{{product_id}}"),
    ("DELETE", f"{API}/actuarial/products/{{product_id}}"),
    ("GET", f"{API}/actuarial/products/{{product_id}}/margins"),
    ("POST", f"{API}/actuarial/quotes"),
    ("GET", f"{API}/actuarial/quotes/{{quote_id}}/simulation"),
    ("POST", f"{API}/actuarial/triangles"),
    ("GET", f"{API}/actuarial/triangles/{{triangle_id}}"),
    ("DELETE", f"{API}/actuarial/triangles/{{triangle_id}}"),
    # Each user has one agent, and only reaches its own decisions.
    ("GET", f"{API}/agent"),
    ("POST", f"{API}/agent"),
    ("PUT", f"{API}/agent/settings"),
    ("POST", f"{API}/agent/start"),
    ("POST", f"{API}/agent/stop"),
    ("POST", f"{API}/agent/restart"),
    ("POST", f"{API}/agent/test"),
    ("GET", f"{API}/agent/decisions"),
    ("GET", f"{API}/agent/decisions/{{decision_id}}"),
    ("PUT", f"{API}/agent/decisions/{{decision_id}}/rating"),
    # Learning: progress, exercises and games belong to the caller.
    ("GET", f"{API}/learning"),
    ("GET", f"{API}/learning/courses/{{course_id}}"),
    ("POST", f"{API}/learning/courses/{{course_id}}/quiz"),
    ("POST", f"{API}/learning/lessons/{{lesson_id}}/finish"),
    ("POST", f"{API}/learning/exercises/{{exercise_id}}/start"),
    ("POST", f"{API}/learning/exercises/{{exercise_id}}/check"),
    ("POST", f"{API}/learning/exercises/{{exercise_id}}/abandon"),
    # Video lessons, streak, demo card and assistant: always those of the caller.
    ("GET", f"{API}/academy/lessons"),
    ("GET", f"{API}/academy/lessons/{{lesson_id}}"),
    ("POST", f"{API}/academy/lessons/{{lesson_id}}/watched"),
    ("POST", f"{API}/academy/lessons/{{lesson_id}}/quiz"),
    ("GET", f"{API}/rewards"),
    ("POST", f"{API}/rewards/claims"),
    ("GET", f"{API}/card"),
    ("PATCH", f"{API}/card"),
    ("POST", f"{API}/card/reveal"),
    ("POST", f"{API}/card/purchases"),
    ("GET", f"{API}/assistant"),
    ("DELETE", f"{API}/assistant"),
    ("POST", f"{API}/assistant/messages"),
    ("GET", f"{API}/scenarios"),
    ("POST", f"{API}/scenarios/{{scenario_id}}/runs"),
    ("GET", f"{API}/scenarios/runs/{{run_id}}"),
    ("PUT", f"{API}/scenarios/runs/{{run_id}}/weeks/{{week}}"),
    ("GET", f"{API}/challenges"),
    ("GET", f"{API}/challenges/{{challenge_id}}"),
    ("POST", f"{API}/challenges/{{challenge_id}}/join"),
    # Portfolio addresses only reach the caller's own portfolios.
    ("GET", f"{API}/portfolios"),
    ("POST", f"{API}/portfolios"),
    ("GET", f"{PORTFOLIO}"),
    ("PATCH", f"{PORTFOLIO}"),
    ("POST", f"{PORTFOLIO}/deposits"),
    ("GET", f"{PORTFOLIO}/performance"),
    ("GET", f"{PORTFOLIO}/intraday"),
    ("PUT", f"{PORTFOLIO}/positions/{{position_id}}/protection"),
    ("GET", f"{PORTFOLIO}/orders"),
    ("POST", f"{PORTFOLIO}/orders"),
    ("POST", f"{PORTFOLIO}/orders/preview"),
    ("POST", f"{PORTFOLIO}/orders/{{order_id}}/cancel"),
    ("GET", f"{PORTFOLIO}/transactions"),
    ("GET", f"{PORTFOLIO}/risk"),
    ("POST", f"{PORTFOLIO}/reset"),
    ("GET", f"{PORTFOLIO}/recommendations"),
    ("POST", f"{PORTFOLIO}/recommendations"),
    ("POST", f"{PORTFOLIO}/recommendations/{{recommendation_id}}/accept"),
    ("POST", f"{PORTFOLIO}/recommendations/{{recommendation_id}}/dismiss"),
}


def all_operations() -> set[tuple[str, str]]:
    paths = create_app().openapi()["paths"]
    return {(method.upper(), path) for path, item in paths.items() for method in item}


def call(client: TestClient, method: str, path: str, headers: dict[str, str]) -> int:
    url = re.sub(r"\{\w+\}", "1", path)
    bodies = {
        f"{API}/users/{{user_id}}": {},
        f"{API}/roles/{{role_id}}/permissions": {"permissions": []},
        f"{API}/parameters/{{key}}": {"value": "0.1"},
        f"{API}/admin/data/assets/{{asset_id}}": {"is_active": True},
        f"{API}/admin/data/replay": {"action": "pause"},
        f"{API}/news/{{article_id}}": {"is_visible": True},
    }
    body = bodies.get(path) if method != "GET" else None
    return client.request(method, url, headers=headers, json=body).status_code


def test_every_address_is_protected(client: TestClient, sign_up: SignUp) -> None:
    """A new address fails this test until it is protected or listed above."""
    operations = all_operations()
    assert operations > PUBLIC | PERSONAL
    user = sign_up("sami")
    for method, path in operations - PUBLIC:
        assert call(client, method, path, {}) == 401, (method, path)
    for method, path in operations - PUBLIC - PERSONAL:
        assert call(client, method, path, user) == 403, (method, path)


def test_permissions_in_code_exist_in_the_database(session: Session) -> None:
    assert set(session.scalars(select(Permission.code))) == {code.value for code in Code}


def test_locking_an_account_takes_effect_at_once(client: TestClient, sign_up: SignUp) -> None:
    user = sign_up("sami")
    user_id = client.get(f"{API}/users/me", headers=user).json()["id"]
    token = client.cookies["refresh_token"]
    admin = sign_up("boss", "administrator")
    url = f"{API}/users/{user_id}"
    assert client.patch(url, json={"status": "locked"}, headers=admin).json()["status"] == "locked"
    assert client.get(f"{API}/users/me", headers=user).status_code == 401
    client.cookies.clear()
    answer = client.post(f"{API}/auth/refresh", headers={"Cookie": f"refresh_token={token}"})
    assert answer.status_code == 401
    # A locked account is not a stolen token.
    actions = [entry["action"] for entry in client.get(f"{API}/audit", headers=admin).json()]
    assert "auth.token_reused" not in actions
    client.patch(url, json={"status": "active"}, headers=admin)
    # The session that was open before the lock stays closed.
    assert client.get(f"{API}/users/me", headers=user).status_code == 401


def test_an_account_manager_cannot_create_administrators(
    client: TestClient, sign_up: SignUp
) -> None:
    admin, manager = sign_up("boss", "administrator"), sign_up("manager")
    ids = {
        u["username"]: u["id"] for u in client.get(f"{API}/users", headers=admin).json()["items"]
    }
    sign_up("sami")
    sami = client.get(f"{API}/users", params={"search": "sami"}, headers=admin).json()["items"][0]
    role = next(r for r in client.get(f"{API}/roles", headers=admin).json() if r["name"] == "user")
    codes = [p["code"] for p in role["permissions"]] + ["users.manage"]
    url = f"{API}/roles/{role['id']}/permissions"
    assert client.put(url, json={"permissions": codes}, headers=admin).status_code == 200

    promote = client.patch(
        f"{API}/users/{sami['id']}", json={"role": "administrator"}, headers=manager
    )
    lock = client.patch(f"{API}/users/{ids['boss']}", json={"status": "locked"}, headers=manager)
    assert promote.status_code == lock.status_code == 403
    allowed = client.patch(f"{API}/users/{sami['id']}", json={"status": "locked"}, headers=manager)
    assert allowed.status_code == 200


def test_role_change_is_effective_and_recorded(client: TestClient, sign_up: SignUp) -> None:
    user = sign_up("sami")
    user_id = client.get(f"{API}/users/me", headers=user).json()["id"]
    admin = sign_up("boss", "administrator")
    client.patch(f"{API}/users/{user_id}", json={"role": "administrator"}, headers=admin)
    assert client.get(f"{API}/audit", headers=user).status_code == 200
    entry = client.get(f"{API}/audit", headers=admin).json()[0]
    assert (entry["username"], entry["entity_name"]) == ("boss", "sami")
    assert entry["before_data"] == {"role": "user", "status": "active"}
    assert entry["after_data"] == {"role": "administrator", "status": "active"}


def test_removing_a_permission_blocks_the_action(client: TestClient, sign_up: SignUp) -> None:
    user, admin = sign_up("sami"), sign_up("boss", "administrator")
    roles = {role["name"]: role["id"] for role in client.get(f"{API}/roles", headers=admin).json()}
    assert client.get(f"{API}/parameters", headers=user).status_code == 200
    url = f"{API}/roles/{roles['user']}/permissions"
    assert client.put(url, json={"permissions": []}, headers=admin).status_code == 200
    assert client.get(f"{API}/parameters", headers=user).status_code == 403
    assert client.put(url, json={"permissions": ["nope"]}, headers=admin).status_code == 422
    own = f"{API}/roles/{roles['administrator']}/permissions"
    assert client.put(own, json={"permissions": ["audit.read"]}, headers=admin).status_code == 409


def test_administrators_cannot_lock_themselves_out(client: TestClient, sign_up: SignUp) -> None:
    admin = sign_up("boss", "administrator")
    own_id = client.get(f"{API}/users/me", headers=admin).json()["id"]
    answer = client.patch(f"{API}/users/{own_id}", json={"role": "user"}, headers=admin)
    assert answer.status_code == 409


def test_user_list_hides_personal_data(client: TestClient, sign_up: SignUp) -> None:
    admin = sign_up("boss", "administrator")
    sign_up("sami")
    answer = client.get(f"{API}/users", params={"search": "SAM"}, headers=admin)
    assert answer.json()["total"] == 1
    assert "example.com" not in answer.text and "Test Person" not in answer.text


def test_profile_update(client: TestClient, sign_up: SignUp) -> None:
    body = {"full_name": "  New Name ", "experience_level": "advanced"}
    profile = client.put(f"{API}/users/me", json=body, headers=sign_up("sami")).json()
    assert (profile["full_name"], profile["experience_level"]) == ("New Name", "advanced")


def test_make_admin_command(session: Session, sign_up: SignUp) -> None:
    sign_up("sami")
    make_admin(session, "Sami")
    assert session.scalars(select(User)).one().role.name == "administrator"
    with pytest.raises(NotFoundError):
        make_admin(session, "nobody")
