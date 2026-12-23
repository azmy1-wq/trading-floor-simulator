from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.rewards import service
from app.modules.rewards.models import LearningDay, RewardPoint
from app.modules.users.models import User

URL = "/api/v1/rewards"
CLAIMS = "/api/v1/admin/rewards/claims"
SignUp = Callable[..., dict[str, str]]


@pytest.fixture
def user(sign_up: SignUp) -> dict[str, str]:
    return sign_up("sami")


def get(client: TestClient, path: str, headers: dict[str, str]) -> Any:
    answer = client.get(path, headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def give(session: Session, points: int) -> None:
    user_id = session.scalars(select(User.id).where(User.username == "sami")).one()
    session.add(
        RewardPoint(user_id=user_id, source="video", source_id=999, label="Test", points=points)
    )
    session.commit()


def test_a_new_user_starts_as_an_explorer(client: TestClient, user: dict[str, str]) -> None:
    rewards = get(client, URL, user)
    assert (rewards["points"], rewards["level"], rewards["claim"]) == (0, 0, None)
    assert [level["is_reached"] for level in rewards["levels"]] == [True] + [False] * 4
    assert len(rewards["streak"]["week"]) == 7
    assert rewards["streak"]["next_bonus_days"] == 3


def test_a_streak_gives_its_bonus_once(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    account = session.scalars(select(User).where(User.username == "sami")).one()
    today = service.now().date()
    session.add_all(
        LearningDay(user_id=account.id, day=today - timedelta(days=day)) for day in (1, 2)
    )
    for _ in range(2):
        service.record(session, account, "video", 1, "One")
    session.commit()
    rewards = get(client, URL, user)
    assert rewards["streak"]["current"] == 3
    assert rewards["points"] == service.POINTS["video"] + service.STREAK_BONUS[3]
    assert rewards["streak"]["next_bonus_days"] == 7


@pytest.mark.parametrize(("points", "level"), [(0, 0), (149, 0), (150, 1), (700, 3), (5000, 4)])
def test_levels(points: int, level: int) -> None:
    assert service.level_of(points) == level


def test_all_the_lessons_are_enough_for_the_prize(session: Session) -> None:
    from app.modules.academy.models import VideoLesson

    lessons = len(session.scalars(select(VideoLesson.id)).all())
    assert lessons * (service.POINTS["video"] + service.POINTS["video_quiz"]) >= service.GOAL


def test_the_prize_waits_for_a_decision_then_reaches_the_card(
    client: TestClient, session: Session, user: dict[str, str], sign_up: SignUp
) -> None:
    assert client.post(f"{URL}/claims", headers=user).status_code == 409
    give(session, 1000)
    before = get(client, "/api/v1/card", user)["balance"]
    assert client.post(f"{URL}/claims", headers=user).json()["status"] == "pending"
    assert client.post(f"{URL}/claims", headers=user).status_code == 409
    assert get(client, "/api/v1/card", user)["balance"] == before

    assert client.get(CLAIMS, headers=user).status_code == 403
    admin = sign_up("boss", "administrator")
    [claim] = get(client, CLAIMS, admin)
    assert (claim["username"], claim["points"], claim["status"]) == ("sami", 1000, "pending")
    url = f"{CLAIMS}/{claim['id']}"
    assert client.post(url, json={"decision": "pay"}, headers=user).status_code == 403
    assert client.post(url, json={"decision": "pay"}, headers=admin).status_code == 204
    # Paid once, even if the button is pressed twice.
    assert client.post(url, json={"decision": "pay"}, headers=admin).status_code == 409
    assert get(client, "/api/v1/card", user)["balance"] == before + 100
    assert get(client, URL, user)["claim"]["status"] == "paid"
    assert client.post(f"{URL}/claims", headers=user).status_code == 409
    assert "reward.paid" in set(session.scalars(select(AuditLog.action)))


def test_a_refused_claim_can_be_made_again(
    client: TestClient, session: Session, user: dict[str, str], sign_up: SignUp
) -> None:
    give(session, 1000)
    claim = client.post(f"{URL}/claims", headers=user).json()
    admin = sign_up("boss", "administrator")
    client.post(f"{CLAIMS}/{claim['id']}", json={"decision": "refuse"}, headers=admin)
    assert get(client, URL, user)["claim"]["status"] == "refused"
    assert client.post(f"{URL}/claims", headers=user).status_code == 201
