from typing import Literal

from pydantic import BaseModel


class Liveness(BaseModel):
    status: Literal["ok"] = "ok"


class Readiness(BaseModel):
    status: Literal["ok", "unavailable"]
    database: Literal["connected", "unreachable"]
    schema_version: str | None
    expected_schema_version: str | None
    # Without the worker the API still answers, so this does not change the status.
    worker: Literal["running", "stopped"]
