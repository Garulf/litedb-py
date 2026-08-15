from .database import Collection, LiteDatabase
from .errors import (
    CorruptDatabase,
    EncryptedDatabase,
    LiteDbError,
    NotALiteDbFile,
    UnsupportedVersion,
)

__version__ = "0.1.0"

__all__ = [
    "LiteDatabase",
    "Collection",
    "LiteDbError",
    "NotALiteDbFile",
    "UnsupportedVersion",
    "EncryptedDatabase",
    "CorruptDatabase",
    "__version__",
]
