import pytest

import litedb_py
from litedb_py.errors import (
    CorruptDatabase,
    EncryptedDatabase,
    LiteDbError,
    NotALiteDbFile,
    UnsupportedVersion,
)


def test_hierarchy():
    for exc in (NotALiteDbFile, UnsupportedVersion, EncryptedDatabase, CorruptDatabase):
        assert issubclass(exc, LiteDbError)
    assert issubclass(LiteDbError, Exception)


def test_reexported_from_package():
    assert litedb_py.LiteDbError is LiteDbError
    assert litedb_py.NotALiteDbFile is NotALiteDbFile
    assert litedb_py.UnsupportedVersion is UnsupportedVersion
    assert litedb_py.EncryptedDatabase is EncryptedDatabase
    assert litedb_py.CorruptDatabase is CorruptDatabase
