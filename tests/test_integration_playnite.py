import uuid
from pathlib import Path

import pytest

from litedb_py import LiteDatabase

GAMES_DB = Path.home() / "projects" / "games.db"

pytestmark = pytest.mark.skipif(
    not GAMES_DB.exists(), reason="local Playnite games.db not present"
)


def test_playnite_library_reads_completely():
    with LiteDatabase(GAMES_DB) as db:
        assert db.collections == ["Game"]
        games = db["Game"]
        docs = list(games)
        assert len(docs) == len(games) > 0
        for doc in docs:
            assert isinstance(doc["_id"], uuid.UUID)
        assert all(isinstance(d.get("Name"), str) for d in docs)


def test_playnite_find_by_id_roundtrip():
    with LiteDatabase(GAMES_DB) as db:
        games = db["Game"]
        first = next(iter(games))
        found = games.find_by_id(first["_id"])
        assert found == first
