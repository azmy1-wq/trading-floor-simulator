"""No test calls the World Bank."""

import httpx
import pytest

from app.modules.stress import macro_data


def disconnect(patch: pytest.MonkeyPatch) -> None:
    def fail(client: httpx.Client, last_year: int) -> None:
        raise httpx.ConnectError("no network")

    patch.setattr(macro_data, "fetch", fail)


@pytest.fixture
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    disconnect(monkeypatch)
