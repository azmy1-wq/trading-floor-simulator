from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.actuarial import service
from app.modules.actuarial.schemas import (
    ClassMargin,
    ModelRead,
    ModelWrite,
    Overview,
    ProductRead,
    ProductWrite,
    QuoteRead,
    QuoteWrite,
    SimulationRead,
    TriangleRead,
    TriangleWrite,
    VariableName,
)
from app.modules.users.models import User

Actuary = Annotated[User, Depends(require(Permission.ACTUARIAL_USE))]

router = APIRouter(prefix="/actuarial", tags=["insurance"])


@router.get("")
def read_overview(user: Actuary, session: SessionDep) -> Overview:
    return service.read_overview(session, user)


@router.post("/models", status_code=201)
def create_model(data: ModelWrite, user: Actuary, session: SessionDep) -> ModelRead:
    """Train a pricing model on the chosen variables."""
    return service.create_model(session, user, data)


@router.delete("/models/{model_id}", status_code=204)
def delete_model(model_id: int, user: Actuary, session: SessionDep) -> None:
    service.delete_model(session, user, model_id)


@router.post("/products", status_code=201)
def create_product(data: ProductWrite, user: Actuary, session: SessionDep) -> ProductRead:
    return service.create_product(session, user, data)


@router.put("/products/{product_id}")
def update_product(
    product_id: int, data: ProductWrite, user: Actuary, session: SessionDep
) -> ProductRead:
    return service.update_product(session, user, product_id, data)


@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, user: Actuary, session: SessionDep) -> None:
    service.delete_product(session, user, product_id)


@router.get("/products/{product_id}/margins")
def read_margins(
    product_id: int, variable: VariableName, user: Actuary, session: SessionDep
) -> list[ClassMargin]:
    """Premiums and claims by class, on contracts that the model did not see."""
    return service.read_margins(session, user, product_id, variable)


@router.post("/quotes", status_code=201)
def create_quote(data: QuoteWrite, user: Actuary, session: SessionDep) -> QuoteRead:
    """Price a product for one profile."""
    return service.create_quote(session, user, data)


@router.get("/quotes/{quote_id}/simulation")
def simulate(
    quote_id: int,
    user: Actuary,
    session: SessionDep,
    contracts: Annotated[int, Query(ge=1, le=100_000)] = 10_000,
    premium: Annotated[float | None, Query(ge=0, le=1e6)] = None,
) -> SimulationRead:
    """Possible results of many similar contracts. `premium`: price charged, if different."""
    return service.simulate(session, user, quote_id, contracts, premium)


@router.post("/triangles", status_code=201)
def create_triangle(data: TriangleWrite, user: Actuary, session: SessionDep) -> TriangleRead:
    return service.create_triangle(session, user, data)


@router.get("/triangles/{triangle_id}")
def read_triangle(triangle_id: int, user: Actuary, session: SessionDep) -> TriangleRead:
    """A triangle, with its Chain Ladder reserve."""
    return service.read_triangle(session, user, triangle_id)


@router.delete("/triangles/{triangle_id}", status_code=204)
def delete_triangle(triangle_id: int, user: Actuary, session: SessionDep) -> None:
    service.delete_triangle(session, user, triangle_id)
