from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.market.models import Asset
from app.modules.users.models import User
from app.modules.watchlist.models import WatchlistItem


def list_symbols(session: Session, user: User) -> list[str]:
    """In the order in which they were added. Prices come from the market itself."""
    return list(
        session.scalars(
            select(Asset.symbol)
            .join(WatchlistItem, WatchlistItem.asset_id == Asset.id)
            .where(WatchlistItem.user_id == user.id, Asset.is_active)
            .order_by(WatchlistItem.created_at, Asset.symbol)
        )
    )


def _asset_id(session: Session, symbol: str) -> int:
    asset_id = session.scalar(
        select(Asset.id).where(Asset.symbol == symbol.upper(), Asset.is_active)
    )
    if asset_id is None:
        raise NotFoundError(f"Unknown asset: {symbol}")
    return asset_id


def add(session: Session, user: User, symbol: str) -> list[str]:
    session.execute(
        insert(WatchlistItem)
        .values(user_id=user.id, asset_id=_asset_id(session, symbol))
        .on_conflict_do_nothing()
    )
    session.commit()
    return list_symbols(session, user)


def remove(session: Session, user: User, symbol: str) -> list[str]:
    session.execute(
        delete(WatchlistItem).where(
            WatchlistItem.user_id == user.id, WatchlistItem.asset_id == _asset_id(session, symbol)
        )
    )
    session.commit()
    return list_symbols(session, user)
