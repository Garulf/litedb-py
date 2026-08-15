__version__ = "0.1.0"

from .errors import (
    CorruptDatabase,
    EncryptedDatabase,
    LiteDbError,
    NotALiteDbFile,
    UnsupportedVersion,
)

__all__ = [
    "LiteDbError",
    "NotALiteDbFile",
    "UnsupportedVersion",
    "EncryptedDatabase",
    "CorruptDatabase",
    "__version__",
]
