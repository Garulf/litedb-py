"""Decoder for BSON documents as stored by LiteDB v4 (standard BSON subset
plus LiteDB's 0x13 .NET-decimal extension)."""
from __future__ import annotations

import struct
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from .errors import CorruptDatabase

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_MS_MIN = -62135596800000
_MS_MAX = 253402300800000


class _Sentinel:
    __slots__ = ("_name",)

    def __init__(self, name: str):
        self._name = name

    def __repr__(self) -> str:
        return self._name


MIN_VALUE = _Sentinel("MIN_VALUE")
MAX_VALUE = _Sentinel("MAX_VALUE")


def decode_document(data: bytes, offset: int = 0) -> dict:
    document, _ = _read_document(data, offset)
    return document


def _read_document(data: bytes, offset: int):
    (length,) = struct.unpack_from("<i", data, offset)
    if length < 5 or offset + length > len(data):
        raise CorruptDatabase("invalid document length")
    end = offset + length - 1
    pos = offset + 4
    document = {}
    while pos < end:
        type_byte = data[pos]
        name, pos = _read_cstring(data, pos + 1)
        document[name], pos = _read_value(type_byte, data, pos)
    if data[end] != 0:
        raise CorruptDatabase("document missing trailing zero byte")
    return document, end + 1


def _read_cstring(data: bytes, pos: int):
    end = data.index(b"\x00", pos)
    return data[pos:end].decode("utf-8"), end + 1


def _read_value(type_byte: int, data: bytes, pos: int):
    if type_byte == 0x01:
        return struct.unpack_from("<d", data, pos)[0], pos + 8
    if type_byte == 0x02:
        (n,) = struct.unpack_from("<i", data, pos)
        if n < 1:
            raise CorruptDatabase(f"invalid string length {n}")
        return data[pos + 4 : pos + 3 + n].decode("utf-8"), pos + 4 + n
    if type_byte == 0x03:
        return _read_document(data, pos)
    if type_byte == 0x04:
        document, pos = _read_document(data, pos)
        return list(document.values()), pos
    if type_byte == 0x05:
        (n,) = struct.unpack_from("<i", data, pos)
        if n < 0:
            raise CorruptDatabase(f"invalid binary length {n}")
        subtype = data[pos + 4]
        raw = bytes(data[pos + 5 : pos + 5 + n])
        pos += 5 + n
        if subtype == 0x04:
            return uuid.UUID(bytes_le=raw), pos
        return raw, pos
    if type_byte == 0x07:
        return bytes(data[pos : pos + 12]), pos + 12
    if type_byte == 0x08:
        return data[pos] != 0, pos + 1
    if type_byte == 0x09:
        (ms,) = struct.unpack_from("<q", data, pos)
        return _datetime_from_ms(ms), pos + 8
    if type_byte == 0x0A:
        return None, pos
    if type_byte == 0x10:
        return struct.unpack_from("<i", data, pos)[0], pos + 4
    if type_byte == 0x12:
        return struct.unpack_from("<q", data, pos)[0], pos + 8
    if type_byte == 0x13:
        return _decimal_from_bits(data, pos), pos + 16
    if type_byte == 0xFF:
        return MIN_VALUE, pos
    if type_byte == 0x7F:
        return MAX_VALUE, pos
    raise CorruptDatabase(f"unknown BSON type byte 0x{type_byte:02x}")


def _datetime_from_ms(ms: int) -> datetime:
    if ms <= _MS_MIN:
        return datetime.min.replace(tzinfo=timezone.utc)
    if ms >= _MS_MAX:
        return datetime.max.replace(tzinfo=timezone.utc)
    return _EPOCH + timedelta(milliseconds=ms)


def _decimal_from_bits(data: bytes, pos: int) -> Decimal:
    lo, mid, hi, flags = struct.unpack_from("<IIII", data, pos)
    unscaled = (hi << 64) | (mid << 32) | lo
    scale = (flags >> 16) & 0xFF
    sign = 1 if flags & 0x80000000 else 0
    return Decimal((sign, tuple(int(d) for d in str(unscaled)), -scale))
