"""Walks LiteDB v4 structures: collection pages, the primary-key skip-list
index, data blocks, and extend-page overflow chains."""
from __future__ import annotations

import struct
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from . import bson
from .errors import CorruptDatabase
from .pages import (
    EMPTY_PAGE_ID,
    PAGE_COLLECTION,
    PAGE_DATA,
    PAGE_EXTEND,
    PAGE_HEADER_SIZE,
    PAGE_INDEX,
    PAGE_SIZE,
    parse_header_page,
    read_page_address,
    read_page_header,
    read_string,
)

_TICKS_EPOCH = datetime(1, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class CollectionInfo:
    name: str
    document_count: int
    pk_head: tuple
    pk_tail: tuple


@dataclass(frozen=True)
class IndexNode:
    slot: int
    key_type: int
    key_bytes: bytes
    data_block: tuple
    next0: tuple


class LiteFile:
    def __init__(self, data: bytes):
        if len(data) < PAGE_SIZE:
            raise CorruptDatabase("file smaller than one page")
        self._data = data
        self.header = parse_header_page(self.page(0))
        self._index_pages: dict = {}

    def page(self, page_id: int) -> bytes:
        start = page_id * PAGE_SIZE
        chunk = self._data[start : start + PAGE_SIZE]
        if len(chunk) < PAGE_SIZE:
            raise CorruptDatabase(f"page {page_id} beyond end of file")
        return chunk

    def collection(self, name: str) -> CollectionInfo:
        page = self.page(self.header.collections[name])
        header = read_page_header(page)
        if header.page_type != PAGE_COLLECTION:
            raise CorruptDatabase(f"expected collection page, got type {header.page_type}")
        pos = PAGE_HEADER_SIZE
        col_name, pos = read_string(page, pos)
        (document_count,) = struct.unpack_from("<q", page, pos)
        pos += 8 + 4  # DocumentCount + FreeDataPageID
        _field, pos = read_string(page, pos)  # PK slot: "_id=$._id"
        pos += 1  # Unique flag
        pk_head, pos = read_page_address(page, pos)
        pk_tail, pos = read_page_address(page, pos)
        return CollectionInfo(col_name, document_count, pk_head, pk_tail)

    def iter_pk_nodes(self, info: CollectionInfo):
        node = self._node(info.pk_head)
        visited = {info.pk_head}
        while node.next0[0] != EMPTY_PAGE_ID:
            address = node.next0
            if address == info.pk_tail or address == info.pk_head:
                return
            if address in visited:
                raise CorruptDatabase(f"index cycle detected at node {address}")
            visited.add(address)
            node = self._node(address)
            yield node

    def read_document(self, data_block_address: tuple) -> dict:
        page_id, wanted = data_block_address
        page = self.page(page_id)
        header = read_page_header(page)
        if header.page_type != PAGE_DATA:
            raise CorruptDatabase(f"expected data page at {page_id}, got type {header.page_type}")
        pos = PAGE_HEADER_SIZE
        for _ in range(header.item_count):
            block_index, extend_page_id, size = struct.unpack_from("<HIH", page, pos)
            pos += 8
            data = page[pos : pos + size]
            pos += size
            if block_index == wanted:
                if extend_page_id != EMPTY_PAGE_ID:
                    data = bytes(data) + self._read_extend_chain(extend_page_id)
                return bson.decode_document(data)
        raise CorruptDatabase(f"data block {wanted} not found on page {page_id}")

    def _read_extend_chain(self, page_id: int) -> bytes:
        chunks = []
        visited = set()
        while page_id != EMPTY_PAGE_ID:
            if page_id in visited:
                raise CorruptDatabase(f"extend page cycle detected at page {page_id}")
            visited.add(page_id)
            page = self.page(page_id)
            header = read_page_header(page)
            if header.page_type != PAGE_EXTEND:
                raise CorruptDatabase(f"expected extend page at {page_id}, got type {header.page_type}")
            chunks.append(page[PAGE_HEADER_SIZE : PAGE_HEADER_SIZE + header.item_count])
            page_id = header.next_page_id
        return b"".join(chunks)

    def _node(self, address: tuple) -> IndexNode:
        page_id, index = address
        nodes = self._index_pages.get(page_id)
        if nodes is None:
            nodes = _parse_index_page(self.page(page_id))
            self._index_pages[page_id] = nodes
        try:
            return nodes[index]
        except KeyError:
            raise CorruptDatabase(f"index node {index} not found on page {page_id}") from None


def _parse_index_page(page: bytes) -> dict:
    header = read_page_header(page)
    if header.page_type != PAGE_INDEX:
        raise CorruptDatabase(f"expected index page at {header.page_id}, got type {header.page_type}")
    nodes = {}
    pos = PAGE_HEADER_SIZE
    for _ in range(header.item_count):
        own_index, levels, slot = struct.unpack_from("<HBB", page, pos)
        pos += 4
        pos += 12  # PrevNode + NextNode (same-document key list, unused here)
        (key_length,) = struct.unpack_from("<H", page, pos)
        pos += 2
        key_type = page[pos]
        key_bytes = bytes(page[pos + 1 : pos + 1 + key_length])
        pos += 1 + key_length
        data_block, pos = read_page_address(page, pos)
        next0 = None
        for level in range(levels):
            _prev, pos = read_page_address(page, pos)
            forward, pos = read_page_address(page, pos)
            if level == 0:
                next0 = forward
        nodes[own_index] = IndexNode(slot, key_type, key_bytes, data_block, next0)
    return nodes


def decode_index_key(key_type: int, key_bytes: bytes):
    if key_type == 0:
        return bson.MIN_VALUE
    if key_type == 1:
        return None
    if key_type == 2:
        return struct.unpack("<i", key_bytes)[0]
    if key_type == 3:
        return struct.unpack("<q", key_bytes)[0]
    if key_type == 4:
        return struct.unpack("<d", key_bytes)[0]
    if key_type == 5:
        lo, mid, hi, flags = struct.unpack("<IIII", key_bytes)
        sign = 1 if flags & 0x80000000 else 0
        scale = (flags >> 16) & 0xFF
        unscaled = (hi << 64) | (mid << 32) | lo
        return Decimal((sign, tuple(int(d) for d in str(unscaled)), -scale))
    if key_type == 6:
        return key_bytes.decode("utf-8")
    if key_type == 9:
        return key_bytes
    if key_type == 10:
        return key_bytes
    if key_type == 11:
        return uuid.UUID(bytes_le=key_bytes)
    if key_type == 12:
        return key_bytes[0] != 0
    if key_type == 13:
        (ticks,) = struct.unpack("<q", key_bytes)
        return _TICKS_EPOCH + timedelta(microseconds=ticks // 10)
    if key_type == 14:
        return bson.MAX_VALUE
    raise CorruptDatabase(f"unsupported index key type {key_type}")
