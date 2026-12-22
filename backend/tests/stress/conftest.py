import pytest
from sqlalchemy.orm import Session

from app.modules.stress import macro_models


@pytest.fixture
def model(session: Session, offline: None) -> None:
    """The model of bad loans, trained on simulated countries."""
    macro_models.update(session, retrain=False)
    session.commit()
