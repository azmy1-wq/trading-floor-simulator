from pathlib import Path

import pytest

from app.core.config import get_settings
from app.core.encryption import master_secret


def test_production_reads_the_file_but_never_creates_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "app-secret"
    settings = get_settings()
    monkeypatch.setattr(settings, "app_secret", None)
    monkeypatch.setattr(settings, "app_secret_file", path)
    monkeypatch.setattr(settings, "environment", "production")
    # The undecorated function: the cached secret serves the other tests.
    read = master_secret.__wrapped__
    with pytest.raises(RuntimeError):
        read()
    assert not path.exists()
    path.write_text("s" * 40)
    assert read() == b"s" * 40
