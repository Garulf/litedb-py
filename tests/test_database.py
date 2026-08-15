import uuid
from pathlib import Path

import pytest

from litedb_py import EncryptedDatabase, LiteDatabase, NotALiteDbFile

FIXTURES = Path(__file__).parent / "fixtures"


def test_context_manager_and_collections():
    with LiteDatabase(FIXTURES / "multi.db") as db:
        assert sorted(db.collections) == ["alpha", "beta"]


def test_iteration_and_len():
    with LiteDatabase(FIXTURES / "guids.db") as db:
        games = db["games"]
        assert len(games) == 3
        names = [doc["Name"] for doc in games]
        assert names == ["Game 1", "Game 2", "Game 3"]


def test_find_by_id():
    with LiteDatabase(FIXTURES / "guids.db") as db:
        games = db["games"]
        target = uuid.UUID("00000000-0000-0000-0000-000000000002")
        doc = games.find_by_id(target)
        assert doc["Name"] == "Game 2"
        assert games.find_by_id(uuid.uuid4()) is None


def test_find_by_id_int_key():
    with LiteDatabase(FIXTURES / "types.db") as db:
        assert db["types"].find_by_id(2)["str"] == "second"


def test_unknown_collection_raises_keyerror():
    with LiteDatabase(FIXTURES / "multi.db") as db:
        with pytest.raises(KeyError):
            db["nope"]


def test_collection_method_alias():
    with LiteDatabase(FIXTURES / "multi.db") as db:
        assert len(db.collection("alpha")) == 1


def test_empty_collection():
    with LiteDatabase(FIXTURES / "empty.db") as db:
        assert len(db["nothing"]) == 0
        assert list(db["nothing"]) == []


def test_encrypted_database_rejected():
    with pytest.raises(EncryptedDatabase):
        LiteDatabase(FIXTURES / "encrypted.db")


def test_not_a_litedb_file(tmp_path):
    junk = tmp_path / "junk.db"
    junk.write_bytes(b"hello world")
    with pytest.raises(NotALiteDbFile):
        LiteDatabase(junk)
