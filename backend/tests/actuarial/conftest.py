import pytest
from sqlalchemy.orm import Session

from app.modules.actuarial import importer, risk_data


@pytest.fixture
def offline_insurance(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test calls OpenML."""

    def fail() -> None:
        raise OSError("no network")

    monkeypatch.setattr(risk_data, "fetch", fail)


@pytest.fixture
def contracts(session: Session, offline_insurance: None) -> None:
    """Invented contracts, in the database."""
    importer.run(session, {})
    session.commit()
