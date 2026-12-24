from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Status = Literal["active", "waiting", "closed"]
Language = Literal["fr", "en"]
Trader = Literal["fox", "owl", "panda"]
Mission = Literal[
    "buy",
    "sell",
    "watch",
    "agent",
    "prediction",
    "strategy",
    "proposal",
    "risk",
    "stress",
    "insurance",
    "lesson",
    "assistant",
    "scenario",
    "card",
]
# The interface owns the steps: only their form is checked here.
Step = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,30}$")]


class GuideUpdate(BaseModel):
    status: Status
    mission: Mission | None = None
    step: Step | None = None
    language: Language = "fr"


class GuideRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Status
    mission: Mission | None
    step: Step | None
    language: Language
    trader: Trader
    medals: list[Mission]
