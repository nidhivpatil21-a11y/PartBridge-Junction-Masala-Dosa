import pytest
from app import database


@pytest.fixture(autouse=True)
def isolated_database(monkeypatch, tmp_path):
    """Give each test an isolated SQLite database."""
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test_partbridge.db")
    database.initialize_database()
