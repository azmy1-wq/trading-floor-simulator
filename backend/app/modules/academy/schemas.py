from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

Category = Literal["crypto", "finance", "trading", "technical", "risk", "ai", "derivatives", "defi"]
LessonLevel = Literal["beginner", "intermediate", "advanced"]

VIDEO_HOSTS = {
    "www.youtube.com", "youtube.com", "youtu.be", "www.youtube-nocookie.com", "vimeo.com",
    "player.vimeo.com",
}  # fmt: skip


def _check_video(url: str) -> str:
    """The page shows this address in a frame, so only known players are accepted."""
    parts = urlsplit(url.strip())
    is_file = parts.path.lower().endswith((".mp4", ".webm"))
    if parts.scheme != "https" or not (parts.hostname in VIDEO_HOSTS or is_file):
        raise ValueError("Use an https link to YouTube, Vimeo, or an .mp4 or .webm file.")
    return url.strip()


class LessonSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: Category
    level: LessonLevel
    title: str
    summary: str
    minutes: int
    has_video: bool = False
    is_watched: bool = False
    is_passed: bool = False
    is_complete: bool = False


class VideoQuestion(BaseModel):
    """Without the answer."""

    question: str
    options: list[str]


class VideoLessonRead(LessonSummary):
    video_url: str | None
    transcript: str
    takeaways: list[str]
    questions: list[VideoQuestion]
    quiz_score: float | None = None


class VideoAnswers(BaseModel):
    """Number of the chosen option, in the order of the questions."""

    answers: Annotated[list[Annotated[int, Field(ge=0, le=9)]], Field(min_length=1, max_length=20)]


class VideoMark(BaseModel):
    chosen: int
    correct: int
    explanation: str


class VideoQuizResult(BaseModel):
    score: float
    passed: bool
    results: list[VideoMark]


class VideoLine(BaseModel):
    """What administrators see."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    category: Category
    title: str
    video_url: str | None
    is_published: bool


class VideoUpdate(BaseModel):
    video_url: Annotated[str, Field(max_length=500), AfterValidator(_check_video)] | None
    is_published: bool
