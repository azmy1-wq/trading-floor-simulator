from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Level = Literal["beginner", "professional"]
Topic = Literal["trading", "stock", "bond", "commodity", "currency", "risk", "strategy"]
Widget = Literal["cost", "bond", "currency", "mix"]
RuleName = Literal[
    "min_positions",
    "min_classes",
    "min_invested",
    "max_position",
    "max_value_at_risk",
    "all_protected",
]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)]


class Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Rule(BaseModel):
    """`level`: a number, or a share of the portfolio. Empty for `all_protected`."""

    name: RuleName
    level: Annotated[float, Field(gt=0, le=100)] | None = None

    @model_validator(mode="after")
    def needs_a_level(self) -> Self:
        if (self.level is None) != (self.name == "all_protected"):
            raise ValueError("Every rule needs a level, except the one about stop-losses.")
        return self


class RuleResult(BaseModel):
    name: RuleName
    value: float | None
    level: float
    met: bool


class CourseSummary(BaseModel):
    id: int
    title: str
    summary: str
    level: Level
    topic: Topic
    lessons: int
    lessons_done: int
    has_quiz: bool
    # Best score, or empty before the first attempt.
    quiz_score: float | None
    quiz_passed: bool
    has_exercise: bool
    exercise_passed: bool


class Progress(BaseModel):
    lessons: int
    lessons_done: int
    quizzes: int
    quizzes_passed: int
    exercises: int
    exercises_passed: int
    # First unfinished course, those of the user's level first.
    next_course_id: int | None


class Overview(BaseModel):
    progress: Progress
    courses: list[CourseSummary]


class LessonRead(Read):
    id: int
    title: str
    content: str
    widget: Widget | None
    is_done: bool = False


class QuestionRead(Read):
    """Without the answer."""

    id: int
    question: str
    options: list[str]


class ExerciseRead(BaseModel):
    id: int
    title: str
    instructions: str
    rules: list[Rule]
    # Portfolio of the attempt in progress.
    portfolio_id: int | None


class CourseRead(CourseSummary):
    lesson_list: list[LessonRead]
    questions: list[QuestionRead]
    exercise: ExerciseRead | None
    pass_score: float


class QuizAnswers(BaseModel):
    """Number of the chosen option, by question."""

    answers: Annotated[
        dict[int, Annotated[int, Field(ge=0, le=9)]], Field(min_length=1, max_length=50)
    ]


class AnswerResult(BaseModel):
    question_id: int
    chosen: int
    correct: int
    explanation: str


class QuizResult(BaseModel):
    score: float
    passed: bool
    results: list[AnswerResult]


class ExerciseResult(BaseModel):
    passed: bool
    results: list[RuleResult]


# What an administrator writes.


class LessonWrite(Read):
    # Empty for a new lesson.
    id: int | None = None
    title: Title
    content: LongText
    widget: Widget | None = None


class QuestionWrite(Read):
    id: int | None = None
    question: LongText
    options: Annotated[list[Title], Field(min_length=2, max_length=6)]
    correct_option: Annotated[int, Field(ge=0)]
    explanation: LongText

    @model_validator(mode="after")
    def has_an_answer(self) -> Self:
        if self.correct_option >= len(self.options):
            raise ValueError("The right answer must be one of the options.")
        return self


class ExerciseWrite(Read):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    instructions: LongText
    rules: Annotated[list[Rule], Field(min_length=1, max_length=6)]


class CourseWrite(Read):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    title: Title
    summary: LongText
    level: Level
    topic: Topic
    is_published: bool
    lessons: Annotated[list[LessonWrite], Field(min_length=1, max_length=30)]
    questions: Annotated[list[QuestionWrite], Field(max_length=30)]
    exercise: ExerciseWrite | None = None


class CourseEdit(CourseWrite):
    id: int


class CourseLine(Read):
    id: int
    title: str
    level: Level
    topic: Topic
    is_published: bool
