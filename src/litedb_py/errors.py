class LiteDbError(Exception):
    """Base class for all litedb-py errors."""


class NotALiteDbFile(LiteDbError):
    pass


class UnsupportedVersion(LiteDbError):
    pass


class EncryptedDatabase(LiteDbError):
    pass


class CorruptDatabase(LiteDbError):
    pass
