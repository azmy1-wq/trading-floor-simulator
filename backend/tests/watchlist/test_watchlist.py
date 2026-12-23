from collections.abc import Callable

from fastapi.testclient import TestClient

URL = "/api/v1/watchlist"


def test_each_user_has_a_watchlist(
    client: TestClient, sign_up: Callable[..., dict[str, str]]
) -> None:
    sami, nour = sign_up("sami"), sign_up("nour")
    assert client.put(f"{URL}/aapl", headers=sami).json() == ["AAPL"]
    client.put(f"{URL}/AAPL", headers=sami)
    assert set(client.put(f"{URL}/GOLD", headers=sami).json()) == {"AAPL", "GOLD"}
    assert client.get(URL, headers=nour).json() == []
    assert client.delete(f"{URL}/AAPL", headers=sami).json() == ["GOLD"]
    assert client.get(URL, headers=sami).json() == ["GOLD"]
    assert client.put(f"{URL}/NOPE", headers=sami).status_code == 404
