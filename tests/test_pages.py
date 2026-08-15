import struct

import pytest

from litedb_py.errors import EncryptedDatabase, NotALiteDbFile, UnsupportedVersion
from litedb_py.pages import (
    EMPTY_PAGE_ID,
    PAGE_HEADER,
    PAGE_SIZE,
    HeaderPage,
    parse_header_page,
    read_page_address,
    read_page_header,
    read_string,
)


def make_header_page(
    version: int = 7,
    info: bytes = b"** This is a LiteDB file **",
    password: bytes = b"\x00" * 20,
    collections: dict = None,
) -> bytes:
    if collections is None:
        collections = {"Game": 2}
    page = bytearray(PAGE_SIZE)
    struct.pack_into("<IBIIHH", page, 0, 0, 1, EMPTY_PAGE_ID, EMPTY_PAGE_ID, 1, 0)
    page[25:52] = info.ljust(27, b"\x00")[:27]
    page[52] = version
    struct.pack_into("<H", page, 53, 179)
    struct.pack_into("<I", page, 55, EMPTY_PAGE_ID)
    struct.pack_into("<I", page, 59, 82)
    struct.pack_into("<H", page, 63, 0)
    page[65:85] = password
    page[101] = len(collections)
    pos = 102
    for name, page_id in collections.items():
        raw = name.encode()
        struct.pack_into("<i", page, pos, len(raw))
        pos += 4
        page[pos : pos + len(raw)] = raw
        pos += len(raw)
        struct.pack_into("<I", page, pos, page_id)
        pos += 4
    return bytes(page)


def test_read_page_header():
    page = make_header_page()
    header = read_page_header(page)
    assert header.page_id == 0
    assert header.page_type == PAGE_HEADER
    assert header.prev_page_id == EMPTY_PAGE_ID
    assert header.next_page_id == EMPTY_PAGE_ID
    assert header.item_count == 1
    assert header.free_bytes == 0


def test_parse_header_page():
    header = parse_header_page(make_header_page(collections={"Game": 2, "tag": 5}))
    assert header == HeaderPage(
        change_id=179, last_page_id=82, user_version=0,
        collections={"Game": 2, "tag": 5},
    )


def test_not_a_litedb_file():
    with pytest.raises(NotALiteDbFile):
        parse_header_page(make_header_page(info=b"definitely not a database.."))


def test_v5_file_rejected_with_clear_message():
    with pytest.raises(UnsupportedVersion, match="v5"):
        parse_header_page(make_header_page(version=8))


def test_real_v5_layout_rejected_as_unsupported():
    page = bytearray(PAGE_SIZE)
    struct.pack_into("<IBIIHH", page, 0, 0, 1, EMPTY_PAGE_ID, EMPTY_PAGE_ID, 1, 0)
    page[32:59] = b"** This is a LiteDB file **"
    page[59] = 8
    with pytest.raises(UnsupportedVersion, match="v5"):
        parse_header_page(bytes(page))


def test_other_version_rejected():
    with pytest.raises(UnsupportedVersion):
        parse_header_page(make_header_page(version=6))


def test_encrypted_database_rejected():
    with pytest.raises(EncryptedDatabase):
        parse_header_page(make_header_page(password=b"\x01" + b"\x00" * 19))


def test_read_string():
    data = b"\xff" + struct.pack("<i", 4) + b"Game" + b"\xff"
    value, pos = read_string(data, 1)
    assert value == "Game"
    assert pos == 9


def test_read_page_address():
    data = struct.pack("<IH", 7, 3)
    address, pos = read_page_address(data, 0)
    assert address == (7, 3)
    assert pos == 6
