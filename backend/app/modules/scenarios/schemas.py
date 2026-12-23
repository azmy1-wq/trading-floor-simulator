import datetime as dt
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Change = Annotated[float, Field(ge=-0.5, le=0.5)]
Part = Annotated[float, Field(ge=0, le=1)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Week(BaseModel):
    """Changes as fractions: -0.05 is a fall of 5%."""

    shares: Change
    bonds: Change
    gold: Change
    headline: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""


class Split(BaseModel):
    """Part of the money in each asset. The rest stays in cash."""

    shares: Part
    bonds: Part
    gold: Part

    @model_validator(mode="after")
    def fits(self) -> Self:
        if self.shares + self.bonds + self.gold > 1 + 1e-9:
            raise ValueError("The parts cannot exceed 100%.")
        return self


class Outcome(BaseModel):
    """Returns over the whole scenario."""

    result: float
    shares_only: float
    equal_parts: float
    largest_fall: float
    shares_largest_fall: float
    costs: float
    # At least half of the gain of the shares, or at most half of their loss.
    passed: bool


class RunRead(BaseModel):
    id: int
    scenario_id: int
    name: str
    description: str
    kind: Literal["simulated", "historical"]
    # A real period without real prices: the download failed.
    is_invented: bool
    total_weeks: int
    # Weeks already played.
    weeks: list[Week]
    splits: list[Split]
    # Money at the start, then after each week.
    values: list[float]
    cost_rate: float
    outcome: Outcome | None
    # Known at the end only.
    first_day: dt.date | None
    last_day: dt.date | None


class ScenarioRead(BaseModel):
    id: int
    name: str
    description: str
    kind: Literal["simulated", "historical"]
    # A real period without real prices: the download failed.
    is_invented: bool
    total_weeks: int
    open_run_id: int | None
    plays: int
    best_result: float | None
    passed: bool


class ScenarioWrite(BaseModel):
    """`weeks` belongs to simulated scenarios only."""

    model_config = ConfigDict(from_attributes=True)

    name: Name
    description: Words
    is_published: bool
    weeks: Annotated[list[Week], Field(min_length=4, max_length=12)] | None = None


class ScenarioEdit(ScenarioWrite):
    id: int
    kind: Literal["simulated", "historical"]
