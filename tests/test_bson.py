import struct
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from litedb_py import bson
from litedb_py.errors import CorruptDatabase


def doc(*elements: bytes) -> bytes:
    body = b"".join(elements)
    return struct.pack("<i", 4 + len(body) + 1) + body + b"\x00"


def elem(type_byte: int, name: str, payload: bytes) -> bytes:
    return bytes([type_byte]) + name.encode() + b"\x00" + payload


def bson_string(value: str) -> bytes:
    raw = value.encode()
    return struct.pack("<i", len(raw) + 1) + raw + b"\x00"


def test_scalar_types():
    data = doc(
        elem(0x01, "dbl", struct.pack("<d", 3.5)),
        elem(0x02, "str", bson_string("hello")),
        elem(0x08, "yes", b"\x01"),
        elem(0x08, "no", b"\x00"),
        elem(0x0A, "nil", b""),
        elem(0x10, "i32", struct.pack("<i", -42)),
        elem(0x12, "i64", struct.pack("<q", 9007199254740993)),
    )
    assert bson.decode_document(data) == {
        "dbl": 3.5,
        "str": "hello",
        "yes": True,
        "no": False,
        "nil": None,
        "i32": -42,
        "i64": 9007199254740993,
    }


def test_guid_uses_dotnet_byte_order():
    guid = uuid.UUID("14f704ea-db36-41b5-8446-6bafb985e254")
    data = doc(elem(0x05, "g", struct.pack("<i", 16) + b"\x04" + guid.bytes_le))
    assert bson.decode_document(data)["g"] == guid


def test_generic_binary():
    data = doc(elem(0x05, "b", struct.pack("<i", 4) + b"\x00" + b"\x01\x02\x03\xff"))
    assert bson.decode_document(data)["b"] == b"\x01\x02\x03\xff"


def test_objectid_as_bytes():
    oid = bytes.fromhex("507f1f77bcf86cd799439011")
    data = doc(elem(0x07, "o", oid))
    assert bson.decode_document(data)["o"] == oid


def test_datetime_epoch_millis_utc():
    dt = datetime(2020, 5, 17, 12, 34, 56, 789000, tzinfo=timezone.utc)
    ms = 1589718896789
    data = doc(elem(0x09, "d", struct.pack("<q", ms)))
    assert bson.decode_document(data)["d"] == dt


def test_datetime_min_max_sentinels():
    data = doc(
        elem(0x09, "lo", struct.pack("<q", -62135596800000)),
        elem(0x09, "hi", struct.pack("<q", 253402300800000)),
    )
    out = bson.decode_document(data)
    assert out["lo"] == datetime.min.replace(tzinfo=timezone.utc)
    assert out["hi"] == datetime.max.replace(tzinfo=timezone.utc)


def test_decimal_dotnet_bits():
    # 12345.6789 = unscaled 123456789, scale 4
    payload = struct.pack("<iiii", 123456789, 0, 0, 4 << 16)
    data = doc(elem(0x13, "d", payload))
    assert bson.decode_document(data)["d"] == Decimal("12345.6789")


def test_decimal_negative():
    payload = struct.pack("<iiiI", 15, 0, 0, (1 << 31) | (1 << 16))
    data = doc(elem(0x13, "d", payload))
    assert bson.decode_document(data)["d"] == Decimal("-1.5")


def test_nested_document_and_array():
    inner = doc(elem(0x10, "a", struct.pack("<i", 1)))
    arr = doc(
        elem(0x10, "0", struct.pack("<i", 1)),
        elem(0x02, "1", bson_string("two")),
    )
    data = doc(elem(0x03, "sub", inner), elem(0x04, "arr", arr))
    assert bson.decode_document(data) == {"sub": {"a": 1}, "arr": [1, "two"]}


def test_min_max_value_sentinels():
    data = doc(elem(0xFF, "lo", b""), elem(0x7F, "hi", b""))
    out = bson.decode_document(data)
    assert out["lo"] is bson.MIN_VALUE
    assert out["hi"] is bson.MAX_VALUE
    assert repr(bson.MIN_VALUE) == "MIN_VALUE"


def test_unknown_type_byte_raises():
    data = doc(elem(0x42, "x", b""))
    with pytest.raises(CorruptDatabase):
        bson.decode_document(data)


def test_missing_trailing_zero_raises():
    data = doc(elem(0x10, "a", struct.pack("<i", 1)))
    broken = data[:-1] + b"\x01"
    with pytest.raises(CorruptDatabase):
        bson.decode_document(broken)


def test_negative_string_length_raises():
    data = doc(elem(0x02, "s", struct.pack("<i", -1) + b""))
    with pytest.raises(CorruptDatabase):
        bson.decode_document(data)


def test_negative_binary_length_raises():
    data = doc(elem(0x05, "b", struct.pack("<i", -1) + b"\x00"))
    with pytest.raises(CorruptDatabase):
        bson.decode_document(data)


def test_decode_at_offset():
    data = b"\xde\xad" + doc(elem(0x10, "a", struct.pack("<i", 7)))
    assert bson.decode_document(data, offset=2) == {"a": 7}
