from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, StringConstraints, model_validator

Status = Literal["upcoming", "running", "finished"]


class ChallengeRead(BaseModel):
    id: int
    title: str
    description: str
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    status: Status
    participants: int
    has_joined: bool
    # The caller's own portfolio, while the challenge is open.
    portfolio_id: int | None


class RankingLine(BaseModel):
    rank: int
    username: str
    total_return: float
    is_me: bool


class ChallengeDetail(ChallengeRead):
    ranking: list[RankingLine]


class ChallengeWrite(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def ends_after_the_start(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("The end must be after the start.")
        return self
