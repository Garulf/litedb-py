"""LiteDB v4 page-level structures: 4096-byte pages, common page header,
and the file's header page (page 0)."""
from __future__ import annotations

import struct
from dataclasses import dataclass

from .errors import EncryptedDatabase, NotALiteDbFile, UnsupportedVersion

PAGE_SIZE = 4096
PAGE_HEADER_SIZE = 25
EMPTY_PAGE_ID = 0xFFFFFFFF
EMPTY_ADDRESS = (0xFFFFFFFF, 0xFFFF)

PAGE_EMPTY = 0
PAGE_HEADER = 1
PAGE_COLLECTION = 2
PAGE_INDEX = 3
PAGE_DATA = 4
PAGE_EXTEND = 5

_HEADER_INFO = b"** This is a LiteDB file **"
_FILE_VERSION = 7


@dataclass(frozen=True)
class PageHeader:
    page_id: int
    page_type: int
    prev_page_id: int
    next_page_id: int
    item_count: int
    free_bytes: int


@dataclass(frozen=True)
class HeaderPage:
    change_id: int
    last_page_id: int
    user_version: int
    collections: dict


def read_page_header(page: bytes) -> PageHeader:
    fields = struct.unpack_from("<IBIIHH", page, 0)
    return PageHeader(*fields)


def parse_header_page(page: bytes) -> HeaderPage:
    if page[25:52] != _HEADER_INFO:
        if page[32:59] == _HEADER_INFO:
            raise UnsupportedVersion(
                f"file version {page[59]} (LiteDB v5 format, not supported)"
            )
        raise NotALiteDbFile("missing LiteDB header signature")
    version = page[52]
    if version != _FILE_VERSION:
        hint = " (LiteDB v5 format, not supported)" if version == 8 else ""
        raise UnsupportedVersion(f"file version {version}, expected 7{hint}")
    if any(page[65:85]):
        raise EncryptedDatabase("database is password-protected")
    (change_id,) = struct.unpack_from("<H", page, 53)
    (last_page_id,) = struct.unpack_from("<I", page, 59)
    (user_version,) = struct.unpack_from("<H", page, 63)
    collections = {}
    pos = 102
    for _ in range(page[101]):
        name, pos = read_string(page, pos)
        (page_id,) = struct.unpack_from("<I", page, pos)
        pos += 4
        collections[name] = page_id
    return HeaderPage(change_id, last_page_id, user_version, collections)


def read_string(data: bytes, pos: int):
    (length,) = struct.unpack_from("<i", data, pos)
    value = data[pos + 4 : pos + 4 + length].decode("utf-8")
    return value, pos + 4 + length


def read_page_address(data: bytes, pos: int):
    page_id, index = struct.unpack_from("<IH", data, pos)
    return (page_id, index), pos + 6
