import uuid
from pathlib import Path

import pytest

from litedb_py.engine import LiteFile, decode_index_key
from litedb_py.errors import CorruptDatabase

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> LiteFile:
    return LiteFile((FIXTURES / name).read_bytes())


def test_header_collections():
    lf = load("multi.db")
    assert set(lf.header.collections) == {"alpha", "beta"}


def test_collection_info():
    lf = load("guids.db")
    info = lf.collection("games")
    assert info.name == "games"
    assert info.document_count == 3


def test_iterate_documents_in_id_order():
    lf = load("guids.db")
    info = lf.collection("games")
    docs = [lf.read_document(n.data_block) for n in lf.iter_pk_nodes(info)]
    assert [d["Name"] for d in docs] == ["Game 1", "Game 2", "Game 3"]
    assert docs[0]["_id"] == uuid.UUID("00000000-0000-0000-0000-000000000001")


def test_all_bson_types_roundtrip():
    lf = load("types.db")
    info = lf.collection("types")
    docs = {d["_id"]: d for d in
            (lf.read_document(n.data_block) for n in lf.iter_pk_nodes(info))}
    doc = docs[1]
    assert doc["str"] == "hello"
    assert doc["i64"] == 9007199254740993
    assert doc["dbl"] == 3.5
    assert str(doc["dec"]) == "12345.6789"
    assert doc["yes"] is True and doc["no"] is False
    assert doc["nil"] is None
    assert doc["guid"] == uuid.UUID("14f704ea-db36-41b5-8446-6bafb985e254")
    assert (doc["date"].year, doc["date"].hour) == (2020, 12)
    assert doc["bin"] == bytes([1, 2, 3, 255])
    assert doc["oid"] == bytes.fromhex("507f1f77bcf86cd799439011")
    assert doc["arr"] == [1, "two", 3.5]
    assert doc["sub"] == {"a": 1}
    assert docs[2]["str"] == "second"


def test_document_spanning_extend_pages():
    lf = load("big.db")
    info = lf.collection("big")
    (node,) = list(lf.iter_pk_nodes(info))
    doc = lf.read_document(node.data_block)
    assert doc["blob"] == "x" * 20000
    assert doc["after"] == "end-marker"


def test_empty_collection():
    lf = load("empty.db")
    info = lf.collection("nothing")
    assert info.document_count == 0
    assert list(lf.iter_pk_nodes(info)) == []


def test_page_out_of_range():
    lf = load("multi.db")
    with pytest.raises(CorruptDatabase):
        lf.page(10_000)


def test_decode_index_key_int_and_guid():
    assert decode_index_key(2, b"\x2a\x00\x00\x00") == 42
    guid = uuid.UUID("14f704ea-db36-41b5-8446-6bafb985e254")
    assert decode_index_key(11, guid.bytes_le) == guid


def test_index_keys_match_document_ids():
    lf = load("guids.db")
    info = lf.collection("games")
    for node in lf.iter_pk_nodes(info):
        key = decode_index_key(node.key_type, node.key_bytes)
        assert key == lf.read_document(node.data_block)["_id"]
