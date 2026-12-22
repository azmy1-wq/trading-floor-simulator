import datetime as dt
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.stress.bank import Category
from app.modules.stress.engine import Level
from app.modules.stress.shocks import LIMITS, YEARS, Factor

Text = Annotated[str, Field(min_length=1, max_length=100)]
Group = Literal[
    "capital",
    "bad_loans",
    "profitability",
    "holdings",
    "rate_link",
    "risk_sharing",
    "partnerships",
]
Severity = Literal["10", "20", "100"]


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ScenarioWrite(BaseModel):
    """Sizes in percentage points or in percent, always in the bad direction."""

    name: Text
    description: Annotated[str, Field(max_length=500)] = ""
    shocks: dict[Factor, Annotated[list[float], Field(min_length=YEARS, max_length=YEARS)]]
    is_public: bool = False
    origin: Literal["user", "generated"] = "user"

    @field_validator("name")
    @classmethod
    def name_is_not_blank(cls, name: str) -> str:
        if not name.strip():
            raise ValueError("Give the scenario a name.")
        return name.strip()

    @model_validator(mode="after")
    def sizes_are_possible(self) -> Self:
        for factor, sizes in self.shocks.items():
            if not all(0 <= size <= LIMITS[factor] for size in sizes):
                raise ValueError(f"{factor}: each size must be between 0 and {LIMITS[factor]:g}.")
        self.shocks = {factor: sizes for factor, sizes in self.shocks.items() if any(sizes)}
        if not self.shocks:
            raise ValueError("Give a size to at least one shock.")
        return self


class ScenarioRead(Record):
    id: int
    name: str
    description: str
    origin: Literal["predefined", "user", "generated"]
    is_public: bool
    shocks: dict[Factor, list[float]]


class GeneratedShocks(BaseModel):
    """`cases`: number of real years averaged. `npl_rise`: rise of bad loans then, in points."""

    severity: Severity
    cases: int
    npl_rise: float
    is_synthetic: bool
    shocks: dict[Factor, list[float]]


class BankRead(BaseModel):
    """Amounts in millions. `estimated` lists the figures that the bank does not publish."""

    id: int
    name: str
    category: Category
    is_synthetic: bool
    data_source: str
    fiscal_year: int
    currency: str
    figures: dict[str, float]
    financing_mix: dict[str, float]
    estimated: list[str]


class ModelSummary(BaseModel):
    """`error`: usual error on the bad loan ratio one year ahead, in points."""

    version: int
    countries: int
    is_synthetic: bool
    is_useful: bool
    error: float


class AssumptionsRead(Record):
    loss_given_default: float
    payout: float
    alpha: float
    tier1_minimum: float
    capital_minimum: float


class Overview(BaseModel):
    banks: list[BankRead]
    scenarios: list[ScenarioRead]
    assumptions: AssumptionsRead
    # Empty until the first training.
    model: ModelSummary | None


class TestRequest(BaseModel):
    bank_ids: Annotated[list[int], Field(min_length=1, max_length=10)]
    scenario_ids: Annotated[list[int], Field(min_length=1, max_length=10)]


class Losses(BaseModel):
    """Millions lost in three years, before tax, more than without shocks."""

    credit: float
    market: float
    margin: float
    income: float
    # Taken from the profit of the depositors, not from the bank.
    depositors: float


class Contribution(BaseModel):
    factor: Factor
    effects: dict[str, float]


class RunRead(BaseModel):
    id: int
    bank_id: int
    scenario: str
    resilience_level: Level
    baseline: list[dict[str, float]]
    stressed: list[dict[str, float]]
    losses: Losses
    breaking_point: float | None
    # Effects after three years. They add up to stressed minus baseline.
    contributions: list[Contribution]


class TestSummary(BaseModel):
    id: int
    created_at: dt.datetime
    banks: list[str]
    scenarios: list[str]


class TestRead(TestSummary):
    assumptions: AssumptionsRead
    model: ModelSummary
    bank_details: list[BankRead]
    # Shocks of each scenario, by name.
    shocks: dict[str, dict[Factor, list[float]]]
    runs: list[RunRead]


class GroupEffect(BaseModel):
    group: Group
    effect: float


class Difference(BaseModel):
    """Impacts on the capital ratio. The effects add up to `first_impact - second_impact`."""

    first: str
    second: str
    scenario: str
    first_impact: float
    second_impact: float
    effects: list[GroupEffect]
