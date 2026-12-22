import datetime as dt
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
VariableName = Literal["driver_age", "bonus_malus", "vehicle_age", "vehicle_power", "fuel", "area"]
Rate = Annotated[float, Field(ge=0, le=0.5)]


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DataRead(Record):
    description: str
    contracts: int
    claims: int
    is_synthetic: bool


class VariableRead(BaseModel):
    name: VariableName
    label: str
    classes: list[str]
    # False: the user gives a number, which belongs to one of the classes.
    is_choice: bool


class ModelWrite(BaseModel):
    name: Name
    variables: Annotated[list[VariableName], Field(min_length=1, max_length=6)]


class RiskGroup(BaseModel):
    """Claims per year insured."""

    expected: float
    observed: float


class ModelMetrics(BaseModel):
    """On contracts that the model did not see."""

    contracts: int
    expected_claims: float
    observed_claims: float
    expected_cost: float
    observed_cost: float
    explained: float
    groups: list[RiskGroup]


class TariffRead(BaseModel):
    base_frequency: float
    base_severity: float
    frequency_factors: dict[VariableName, list[float]]
    severity_factors: dict[VariableName, list[float]]


class ModelRead(Record):
    id: int
    name: str
    created_at: dt.datetime
    is_synthetic: bool
    tariff: TariffRead
    metrics: ModelMetrics


class ProductWrite(BaseModel):
    name: Name
    model_id: int
    months: Annotated[int, Field(ge=1, le=12)] = 12
    deductible: Annotated[float, Field(ge=0, le=10_000)] = 0
    coverage_limit: Annotated[float, Field(gt=0, le=1e9)] | None = None
    safety: Rate = 0.05
    expenses: Rate = 0.2
    profit: Annotated[float, Field(ge=0, le=0.3)] = 0.05

    @model_validator(mode="after")
    def limit_is_above_deductible(self) -> Self:
        if self.coverage_limit is not None and self.coverage_limit <= self.deductible:
            raise ValueError("The limit must be higher than the deductible.")
        return self


class ProductRead(ProductWrite, Record):
    id: int


class Profile(BaseModel):
    """An invented driver: no name and no other personal data."""

    driver_age: Annotated[int, Field(ge=18, le=100)]
    bonus_malus: Annotated[int, Field(ge=50, le=350)]
    vehicle_age: Annotated[int, Field(ge=0, le=100)]
    vehicle_power: Annotated[int, Field(ge=4, le=15)]
    fuel: Literal["Diesel", "Regular"]
    area: Literal["A", "B", "C", "D", "E", "F"]


class QuoteWrite(BaseModel):
    product_id: int
    profile: Profile


class PriceRead(BaseModel):
    yearly_frequency: float
    claim_probability: float
    payment_probability: float
    average_claim: float
    average_payment: float
    expected_claims: float
    safety: float
    expenses: float
    profit: float
    premium: float


class Factor(BaseModel):
    """Above 1, the variable makes the contract dearer than the average one."""

    name: VariableName
    label: str
    factor: float


class QuoteRead(BaseModel):
    id: int
    product_id: int
    product: str
    created_at: dt.datetime
    profile: Profile
    price: PriceRead
    # Yearly cost of the average contract, before the terms of the product.
    average_cost: float
    factors: list[Factor]


class SimulationRead(BaseModel):
    contracts: int
    charged: float
    years: int
    premiums: float
    expenses: float
    expected_claims: float
    average_claims: float
    worst_claims: float
    loss_probability: float
    capital: float
    edges: list[float]
    counts: list[int]


class ClassMargin(BaseModel):
    label: str
    years: float
    premiums: float
    flat_premiums: float
    expected_claims: float
    observed_claims: float


class TriangleWrite(BaseModel):
    name: Name
    first_year: Annotated[int, Field(ge=1900, le=2100)]
    amounts: Annotated[
        list[list[Annotated[float, Field(ge=0, le=1e12)]]], Field(min_length=3, max_length=20)
    ]


class TriangleSummary(BaseModel):
    id: int
    name: str
    source: str
    is_public: bool


class ReserveRead(BaseModel):
    factors: list[float]
    completed: list[list[float]]
    paid: list[float]
    final: list[float]
    reserves: list[float]
    total: float
    error: float | None


class TriangleRead(TriangleSummary):
    first_year: int
    amounts: list[list[float]]
    reserve: ReserveRead


class Overview(BaseModel):
    # Empty until the first download.
    data: DataRead | None
    variables: list[VariableRead]
    models: list[ModelRead]
    products: list[ProductRead]
    quotes: list[QuoteRead]
    triangles: list[TriangleSummary]
