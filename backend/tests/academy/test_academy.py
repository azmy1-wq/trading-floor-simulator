from collections import Counter
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.academy.models import VideoLesson
from app.modules.learning.models import Question

URL = "/api/v1/academy/lessons"
ADMIN = "/api/v1/admin/academy/lessons"
SignUp = Callable[..., dict[str, str]]


@pytest.fixture
def user(sign_up: SignUp) -> dict[str, str]:
    return sign_up("sami")


def get(client: TestClient, path: str, headers: dict[str, str]) -> Any:
    answer = client.get(path, headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_the_delivered_lessons_are_complete(session: Session, client: TestClient) -> None:
    lessons = session.scalars(select(VideoLesson)).all()
    assert len(Counter(lesson.category for lesson in lessons)) == 8
    for lesson in lessons:
        assert lesson.transcript and len(lesson.takeaways) == 3 and len(lesson.questions) == 3
        for question in lesson.questions:
            assert 0 <= question["correct_option"] < len(question["options"])


def test_a_lesson_is_complete_after_the_video_and_the_quiz(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    first = get(client, URL, user)[0]
    url = f"{URL}/{first['id']}"
    page = client.get(url, headers=user)
    assert "correct" not in page.text and "explanation" not in page.text
    lesson = session.get_one(VideoLesson, first["id"])
    right = [question["correct_option"] for question in lesson.questions]
    wrong = [(option + 1) % 4 for option in right]

    assert not client.post(f"{url}/quiz", json={"answers": wrong}, headers=user).json()["passed"]
    assert client.post(f"{url}/quiz", json={"answers": right[:1]}, headers=user).status_code == 422
    result = client.post(f"{url}/quiz", json={"answers": right}, headers=user).json()
    assert (result["score"], result["passed"]) == (1, True)
    assert not get(client, url, user)["is_complete"]
    for _ in range(2):
        assert client.post(f"{url}/watched", headers=user).status_code == 204
    # A later failure takes nothing away.
    client.post(f"{url}/quiz", json={"answers": wrong}, headers=user)
    read = get(client, url, user)
    assert (read["is_complete"], read["quiz_score"]) == (True, 1)
    rewards = get(client, "/api/v1/rewards", user)
    assert (rewards["points"], rewards["streak"]["is_done_today"]) == (50, True)


def test_a_course_quiz_gives_points_too(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    course = get(client, "/api/v1/learning", user)["courses"][0]["id"]
    rows = session.execute(
        select(Question.id, Question.correct_option).where(Question.course_id == course)
    )
    answers = {str(question): option for question, option in rows}
    for _ in range(2):
        client.post(
            f"/api/v1/learning/courses/{course}/quiz", json={"answers": answers}, headers=user
        )
    assert get(client, "/api/v1/rewards", user)["points"] == 50


@pytest.mark.parametrize(
    ("url", "status"),
    [
        ("https://www.youtube.com/watch?v=abcdefghijk", 204),
        ("https://example.com/lesson.mp4", 204),
        (None, 204),
        ("http://www.youtube.com/watch?v=abcdefghijk", 422),
        ("https://example.com/page", 422),
        ("javascript:alert(1)//.mp4", 422),
    ],
)
def test_an_administrator_sets_a_video(
    client: TestClient, user: dict[str, str], sign_up: SignUp, url: str | None, status: int
) -> None:
    admin = sign_up("boss", "administrator")
    lesson = get(client, ADMIN, admin)[0]["id"]
    body = {"video_url": url, "is_published": True}
    assert client.put(f"{ADMIN}/{lesson}", json=body, headers=user).status_code == 403
    assert client.put(f"{ADMIN}/{lesson}", json=body, headers=admin).status_code == status
    if status == 204:
        assert get(client, f"{URL}/{lesson}", user)["video_url"] == url


def test_a_hidden_lesson_cannot_be_opened(
    client: TestClient, user: dict[str, str], sign_up: SignUp
) -> None:
    admin = sign_up("boss", "administrator")
    lesson = get(client, ADMIN, admin)[0]["id"]
    client.put(f"{ADMIN}/{lesson}", json={"video_url": None, "is_published": False}, headers=admin)
    assert client.get(f"{URL}/{lesson}", headers=user).status_code == 404
    assert client.post(f"{URL}/{lesson}/watched", headers=user).status_code == 404
