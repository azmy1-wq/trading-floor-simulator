from dataclasses import asdict

import numpy as np
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, InvalidValueError, NotFoundError
from app.modules.actuarial import importer, pricing, reserving, simulation
from app.modules.actuarial.models import (
    ActuarialModel,
    ClaimsTriangle,
    InsuranceProduct,
    InsuranceQuote,
    RiskData,
)
from app.modules.actuarial.pricing import Tariff, Terms
from app.modules.actuarial.risk_data import VARIABLES, Cells, Floats
from app.modules.actuarial.schemas import (
    ClassMargin,
    DataRead,
    Factor,
    ModelRead,
    ModelWrite,
    Overview,
    PriceRead,
    ProductRead,
    ProductWrite,
    Profile,
    QuoteRead,
    QuoteWrite,
    ReserveRead,
    SimulationRead,
    TriangleRead,
    TriangleSummary,
    TriangleWrite,
    VariableName,
    VariableRead,
)
from app.modules.users.models import User

# Of each kind, for one user.
MOST = 30
SHOWN_QUOTES = 20
Owned = type[ActuarialModel] | type[InsuranceProduct] | type[ClaimsTriangle]


def _check_count(session: Session, user: User, kind: Owned) -> None:
    count = session.scalar(select(func.count()).select_from(kind).where(kind.user_id == user.id))
    if (count or 0) >= MOST:
        raise ConflictError(f"You have {MOST} of them. Delete one first.")


def _cells(data: RiskData) -> Cells:
    return Cells.from_json(data.cells)


def _amounts(data: RiskData) -> Floats:
    return np.array(data.claim_amounts, dtype=np.float64)


def read_overview(session: Session, user: User) -> Overview:
    data = importer.latest(session)
    quotes = session.scalars(
        select(InsuranceQuote)
        .join(InsuranceProduct)
        .where(InsuranceProduct.user_id == user.id)
        .order_by(InsuranceQuote.id.desc())
        .limit(SHOWN_QUOTES)
    )
    return Overview(
        data=DataRead.model_validate(data) if data else None,
        variables=[
            VariableRead.model_validate(
                {
                    "name": name,
                    "label": item.label,
                    "classes": list(item.classes),
                    "is_choice": item.starts is None,
                }
            )
            for name, item in VARIABLES.items()
        ],
        models=[
            _model_read(model)
            for model in session.scalars(
                select(ActuarialModel)
                .where(ActuarialModel.user_id == user.id)
                .order_by(ActuarialModel.id.desc())
            )
        ],
        products=[
            ProductRead.model_validate(product)
            for product in session.scalars(
                select(InsuranceProduct)
                .where(InsuranceProduct.user_id == user.id)
                .order_by(InsuranceProduct.id.desc())
            )
        ],
        quotes=[_quote_read(quote) for quote in quotes],
        triangles=[
            _triangle_summary(triangle)
            for triangle in session.scalars(
                select(ClaimsTriangle)
                .where(or_(ClaimsTriangle.user_id.is_(None), ClaimsTriangle.user_id == user.id))
                .order_by(ClaimsTriangle.user_id.is_not(None), ClaimsTriangle.id)
            )
        ],
    )


# --- Pricing models


def _model_read(model: ActuarialModel) -> ModelRead:
    return ModelRead.model_validate(
        {
            "id": model.id,
            "name": model.name,
            "created_at": model.created_at,
            "is_synthetic": model.data.is_synthetic,
            "tariff": model.tariff,
            "metrics": model.metrics,
        }
    )


def _get_model(session: Session, user: User, model_id: int) -> ActuarialModel:
    model = session.get(ActuarialModel, model_id)
    if model is None or model.user_id != user.id:
        raise NotFoundError("Unknown model.")
    return model


def create_model(session: Session, user: User, data: ModelWrite) -> ModelRead:
    """Train and judge the model at once: it takes a fraction of a second."""
    source = importer.latest(session)
    if source is None:
        raise ConflictError("The insurance data is being downloaded. Try again in a minute.")
    _check_count(session, user, ActuarialModel)
    cells = _cells(source)
    chosen = [name for name in VARIABLES if name in data.variables]
    tariff = pricing.learn(cells, chosen)
    model = ActuarialModel(
        user_id=user.id,
        data=source,
        name=data.name,
        tariff=asdict(tariff),
        metrics=pricing.judge(cells, tariff),
    )
    session.add(model)
    session.commit()
    return _model_read(model)


def delete_model(session: Session, user: User, model_id: int) -> None:
    model = _get_model(session, user, model_id)
    used = select(InsuranceProduct.name).where(InsuranceProduct.model_id == model.id).limit(1)
    name = session.scalar(used)
    if name is not None:
        raise ConflictError(f"The product “{name}” uses this model. Delete the product first.")
    session.delete(model)
    session.commit()


# --- Products


def _get_product(session: Session, user: User, product_id: int) -> InsuranceProduct:
    product = session.get(InsuranceProduct, product_id)
    if product is None or product.user_id != user.id:
        raise NotFoundError("Unknown product.")
    return product


def create_product(session: Session, user: User, data: ProductWrite) -> ProductRead:
    _check_count(session, user, InsuranceProduct)
    model = _get_model(session, user, data.model_id)
    product = InsuranceProduct(
        user_id=user.id, model=model, **data.model_dump(exclude={"model_id"})
    )
    session.add(product)
    session.commit()
    return ProductRead.model_validate(product)


def update_product(
    session: Session, user: User, product_id: int, data: ProductWrite
) -> ProductRead:
    """Past quotes keep the terms they were made with."""
    product = _get_product(session, user, product_id)
    product.model = _get_model(session, user, data.model_id)
    for name, value in data.model_dump(exclude={"model_id"}).items():
        setattr(product, name, value)
    session.commit()
    return ProductRead.model_validate(product)


def delete_product(session: Session, user: User, product_id: int) -> None:
    session.delete(_get_product(session, user, product_id))
    session.commit()


def _terms(product: InsuranceProduct) -> Terms:
    return Terms(
        months=product.months,
        deductible=float(product.deductible),
        limit=None if product.coverage_limit is None else float(product.coverage_limit),
        safety=float(product.safety),
        expenses=float(product.expenses),
        profit=float(product.profit),
    )


def read_margins(
    session: Session, user: User, product_id: int, variable: VariableName
) -> list[ClassMargin]:
    product = _get_product(session, user, product_id)
    rows = pricing.margins(
        _cells(product.model.data), Tariff(**product.model.tariff), _terms(product), variable
    )
    return [ClassMargin(**row) for row in rows]


# --- Quotes


def create_quote(session: Session, user: User, data: QuoteWrite) -> QuoteRead:
    product = _get_product(session, user, data.product_id)
    terms, tariff = _terms(product), Tariff(**product.model.tariff)
    source = product.model.data
    profile = {
        name: VARIABLES[name].index(value) for name, value in data.profile.model_dump().items()
    }
    classes = {name: np.array([index]) for name, index in profile.items()}
    price = pricing.price(
        float(tariff.frequency(classes)[0]),
        float(tariff.severity(classes)[0]),
        _amounts(source),
        terms,
    )
    average_cost, factors = pricing.reasons(tariff, _cells(source), profile)
    quote = InsuranceQuote(
        product=product,
        profile=data.profile.model_dump(),
        terms=asdict(terms),
        premium=round(price.premium, 2),
        details={"price": asdict(price), "average_cost": average_cost, "factors": factors},
    )
    session.add(quote)
    session.commit()
    return _quote_read(quote)


def _quote_read(quote: InsuranceQuote) -> QuoteRead:
    factors = [
        Factor.model_validate({"name": name, "label": VARIABLES[name].label, "factor": factor})
        for name, factor in quote.details["factors"].items()
    ]
    return QuoteRead(
        id=quote.id,
        product_id=quote.product.id,
        product=quote.product.name,
        created_at=quote.created_at,
        profile=Profile(**quote.profile),
        price=PriceRead(**quote.details["price"]),
        average_cost=quote.details["average_cost"],
        factors=sorted(factors, key=lambda item: abs(np.log(item.factor)), reverse=True),
    )


def simulate(
    session: Session, user: User, quote_id: int, contracts: int, premium: float | None
) -> SimulationRead:
    """Thousands of possible years for many contracts like this quote."""
    quote = session.get(InsuranceQuote, quote_id)
    if quote is None or quote.product.user_id != user.id:
        raise NotFoundError("Unknown quote.")
    charged = float(quote.premium) if premium is None else premium
    outcome = simulation.simulate(
        contracts,
        charged,
        pricing.Price(**quote.details["price"]),
        _amounts(quote.product.model.data),
        Terms(**quote.terms),
    )
    return SimulationRead(
        contracts=contracts, charged=charged, years=simulation.YEARS, **asdict(outcome)
    )


# --- Reserves


def _triangle_summary(triangle: ClaimsTriangle) -> TriangleSummary:
    return TriangleSummary(
        id=triangle.id,
        name=triangle.name,
        source=triangle.source,
        is_public=triangle.user_id is None,
    )


def _triangle_read(triangle: ClaimsTriangle) -> TriangleRead:
    return TriangleRead(
        **_triangle_summary(triangle).model_dump(),
        first_year=triangle.first_year,
        amounts=triangle.amounts,
        reserve=ReserveRead(**asdict(reserving.chain_ladder(triangle.amounts))),
    )


def read_triangle(session: Session, user: User, triangle_id: int) -> TriangleRead:
    triangle = session.get(ClaimsTriangle, triangle_id)
    if triangle is None or triangle.user_id not in (None, user.id):
        raise NotFoundError("Unknown triangle.")
    return _triangle_read(triangle)


def create_triangle(session: Session, user: User, data: TriangleWrite) -> TriangleRead:
    problem = reserving.check(data.amounts)
    if problem is not None:
        raise InvalidValueError(problem)
    _check_count(session, user, ClaimsTriangle)
    triangle = ClaimsTriangle(
        user_id=user.id,
        name=data.name,
        source="Typed by you",
        first_year=data.first_year,
        amounts=data.amounts,
    )
    session.add(triangle)
    session.commit()
    return _triangle_read(triangle)


def delete_triangle(session: Session, user: User, triangle_id: int) -> None:
    triangle = session.get(ClaimsTriangle, triangle_id)
    if triangle is None or triangle.user_id != user.id:
        raise NotFoundError("Unknown triangle.")
    session.delete(triangle)
    session.commit()
