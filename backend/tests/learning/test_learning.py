from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.learning.models import Course, Question
from app.modules.market.models import LatestQuote
from app.modules.portfolio.models import Portfolio

URL = "/api/v1/learning"
ADMIN = "/api/v1/admin/learning/courses"
SignUp = Callable[..., dict[str, str]]


@pytest.fixture
def user(sign_up: SignUp) -> dict[str, str]:
    return sign_up("sami")


def get(client: TestClient, path: str, headers: dict[str, str]) -> Any:
    answer = client.get(path, headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def right_answers(session: Session, course_id: int) -> dict[str, int]:
    rows = session.execute(
        select(Question.id, Question.correct_option).where(Question.course_id == course_id)
    )
    return {str(question): option for question, option in rows}


def test_the_delivered_courses(client: TestClient, user: dict[str, str]) -> None:
    overview = get(client, URL, user)
    assert {course["topic"] for course in overview["courses"]} >= {
        "stock", "bond", "commodity", "currency",
    }  # fmt: skip
    assert overview["progress"]["lessons_done"] == 0
    assert overview["progress"]["next_course_id"] == overview["courses"][0]["id"]


def test_answers_are_hidden_then_marked_by_the_server(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    course_id = get(client, URL, user)["courses"][0]["id"]
    course = client.get(f"{URL}/courses/{course_id}", headers=user)
    assert "correct" not in course.text and "explanation" not in course.text

    url = f"{URL}/courses/{course_id}/quiz"
    answers = right_answers(session, course_id)
    first, second = list(answers)[:2]
    wrong = {**answers, first: (answers[first] + 1) % 4, second: (answers[second] + 1) % 4}
    result = client.post(url, json={"answers": wrong}, headers=user).json()
    assert (result["score"], result["passed"]) == (0.5, False)
    marked = {str(item["question_id"]): item["correct"] for item in result["results"]}
    assert marked == answers
    missing = dict(list(answers.items())[1:])
    assert client.post(url, json={"answers": missing}, headers=user).status_code == 422

    assert client.post(url, json={"answers": answers}, headers=user).json()["passed"]
    client.post(url, json={"answers": wrong}, headers=user)
    summary = get(client, URL, user)["courses"][0]
    # The best attempt counts.
    assert (summary["quiz_score"], summary["quiz_passed"]) == (1, True)


def test_progress_belongs_to_each_user(
    client: TestClient, user: dict[str, str], sign_up: SignUp
) -> None:
    course = get(client, URL, user)["courses"][1]
    lessons = get(client, f"{URL}/courses/{course['id']}", user)["lesson_list"]
    for _ in range(2):
        answer = client.post(f"{URL}/lessons/{lessons[0]['id']}/finish", headers=user)
        assert answer.status_code == 204
    assert get(client, URL, user)["progress"]["lessons_done"] == 1
    again = get(client, f"{URL}/courses/{course['id']}", user)["lesson_list"]
    assert [lesson["is_done"] for lesson in again] == [True] + [False] * (len(lessons) - 1)
    assert get(client, URL, sign_up("leila"))["progress"]["lessons_done"] == 0


def test_an_exercise_is_graded_from_the_portfolio(
    client: TestClient, session: Session, user: dict[str, str], sign_up: SignUp
) -> None:
    session.execute(update(LatestQuote).values(is_trading=True))
    session.commit()
    course_id = get(client, URL, user)["courses"][0]["id"]
    exercise = get(client, f"{URL}/courses/{course_id}", user)["exercise"]
    url = f"{URL}/exercises/{exercise['id']}"
    assert client.post(f"{url}/check", headers=user).status_code == 409
    portfolio_id = client.post(f"{url}/start", headers=user).json()["portfolio_id"]
    # A second click opens nothing new.
    assert client.post(f"{url}/start", headers=user).json()["portfolio_id"] == portfolio_id
    portfolio = f"/api/v1/portfolios/{portfolio_id}"
    assert not client.post(f"{url}/check", headers=user).json()["passed"]
    assert client.post(f"{portfolio}/reset", headers=user).status_code == 409
    assert client.post(f"{url}/check", headers=sign_up("leila")).status_code == 409

    order = {"symbol": "AAPL", "side": "buy", "quantity": "5", "idempotency_key": str(uuid4())}
    assert client.post(f"{portfolio}/orders", json=order, headers=user).json()["status"] == "filled"
    result = client.post(f"{url}/check", headers=user).json()
    assert [item["met"] for item in result["results"]] == [True, False]
    position = get(client, portfolio, user)["open_positions"][0]
    client.put(
        f"{portfolio}/positions/{position['id']}/protection",
        json={"stop_loss": str(round(position["price"] * 0.9, 2)), "take_profit": None},
        headers=user,
    )
    assert client.post(f"{url}/check", headers=user).json()["passed"]
    assert get(client, URL, user)["progress"]["exercises_passed"] == 1
    # The portfolio of the exercise is closed, and a new attempt starts from zero.
    assert client.get(portfolio, headers=user).status_code == 404
    again = client.post(f"{url}/start", headers=user).json()["portfolio_id"]
    assert again != portfolio_id
    assert client.post(f"{url}/abandon", headers=user).status_code == 204
    assert get(client, URL, user)["progress"]["exercises_passed"] == 1


def test_an_exercise_does_not_use_a_personal_place(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    course_id = get(client, URL, user)["courses"][0]["id"]
    exercise = get(client, f"{URL}/courses/{course_id}", user)["exercise"]
    client.post(f"{URL}/exercises/{exercise['id']}/start", headers=user)
    codes = [
        client.post("/api/v1/portfolios", json={"name": f"P{n}"}, headers=user).status_code
        for n in range(11)
    ]
    assert codes == [201] * 10 + [409]
    purposes = select(func.count()).where(Portfolio.purpose == "exercise")
    assert session.scalar(purposes) == 1


def test_an_administrator_writes_a_course(
    client: TestClient, session: Session, user: dict[str, str], sign_up: SignUp
) -> None:
    admin = sign_up("boss", "administrator")
    course = {
        "title": "Options", "summary": "Later", "level": "professional", "topic": "trading",
        "is_published": False,
        "lessons": [{"title": "One", "content": "Text"}, {"title": "Two", "content": "More"}],
        "questions": [
            {
                "question": "Yes?", "options": ["Yes", "No"], "correct_option": 0,
                "explanation": "Yes.",
            }
        ],
        "exercise": {
            "title": "Do it", "instructions": "Buy.",
            "rules": [{"name": "min_positions", "level": 1}],
        },
    }  # fmt: skip
    created = client.post(ADMIN, json=course, headers=admin)
    assert created.status_code == 201, created.text
    saved = created.json()
    url = f"{ADMIN}/{saved['id']}"
    assert client.get(f"{URL}/courses/{saved['id']}", headers=user).status_code == 404

    client.put(url, json={**saved, "is_published": True}, headers=admin)
    second = saved["lessons"][1]
    client.post(f"{URL}/lessons/{second['id']}/finish", headers=user)
    changed = {
        **saved,
        "is_published": True,
        "lessons": [{**second, "title": "Two, better"}, {"title": "New", "content": "Text"}],
        "exercise": None,
    }
    assert client.put(url, json=changed, headers=admin).json()["exercise"] is None
    lessons = get(client, f"{URL}/courses/{saved['id']}", user)["lesson_list"]
    # The progress follows the lesson, not its place.
    assert [(lesson["title"], lesson["is_done"]) for lesson in lessons] == [
        ("Two, better", True),
        ("New", False),
    ]
    bad = {**course["questions"][0], "correct_option": 2}  # type: ignore[index]
    answer = client.put(url, json={**changed, "questions": [bad]}, headers=admin)
    assert answer.status_code == 422
    entries = get(client, "/api/v1/audit", admin)
    assert "course.created" in {entry["action"] for entry in entries}


def test_a_finished_lesson_can_be_removed(
    client: TestClient, session: Session, user: dict[str, str], sign_up: SignUp
) -> None:
    admin = sign_up("boss", "administrator")
    course_id = session.scalars(select(Course.id).order_by(Course.id)).first()
    course = get(client, f"{ADMIN}/{course_id}", admin)
    client.post(f"{URL}/lessons/{course['lessons'][0]['id']}/finish", headers=user)
    course["lessons"] = course["lessons"][1:]
    assert client.put(f"{ADMIN}/{course_id}", json=course, headers=admin).status_code == 200
    assert get(client, URL, user)["progress"]["lessons_done"] == 0
