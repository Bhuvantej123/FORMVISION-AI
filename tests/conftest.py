import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    """Tests must never touch the developer's real database."""
    monkeypatch.setenv("FORMVISION_DB", str(tmp_path / "test.sqlite3"))
