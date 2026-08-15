# litedb-py

A pure-Python, read-only reader for [LiteDB](https://www.litedb.org/) v4
database files, the embedded NoSQL format used by .NET applications such as
[Playnite](https://playnite.link/). It has zero dependencies and works
anywhere Python runs, no .NET runtime required.

## Install

```bash
pip install litedb-py
```

or with uv:

```bash
uv add litedb-py
```

## Quickstart

```python
from litedb_py import LiteDatabase

with LiteDatabase("games.db") as db:
    print(db.collections)
    games = db["Game"]
    print(len(games))
    for doc in games:
        print(doc["_id"], doc["Name"])
```

## Reading a Playnite library

Playnite stores its library at `%AppData%\Playnite\library\games.db`. That
file is locked while Playnite is running, so copy it elsewhere before opening
it with litedb-py:

```python
import shutil
from litedb_py import LiteDatabase

shutil.copy(r"C:\Users\you\AppData\Roaming\Playnite\library\games.db", "games.db")

with LiteDatabase("games.db") as db:
    games = db["Game"]
    for doc in games:
        print(doc["Name"])
```

## Type mapping

BSON values in the database are decoded to the following Python types:

| BSON type              | Python type               |
| ----------------------- | -------------------------- |
| Guid (binary, subtype 0x04) | `uuid.UUID`            |
| DateTime                | `datetime.datetime` (UTC, aware) |
| Decimal                 | `decimal.Decimal`         |
| ObjectId                | `bytes` (12 bytes)         |
| Array                   | `list`                     |
| Document                | `dict`                     |
| Int32                   | `int`                       |
| Int64                   | `int`                       |
| Double                  | `float`                    |
| String                  | `str`                       |
| Boolean                 | `bool`                      |
| Null                    | `None`                      |
| Binary (generic)        | `bytes`                     |
| MinValue / MaxValue     | module-level sentinel objects |

## Limitations

- Read-only: there is no support for writing, updating, or deleting
  documents.
- LiteDB v4 files only. LiteDB v5 files are rejected with a clear
  `UnsupportedVersion` error rather than being silently misread.
- Encrypted (password-protected) databases are rejected with an
  `EncryptedDatabase` error.
- No query language: iterate a collection and filter in Python, or use
  `find_by_id` to look up a single document by its primary key.

## Development

```bash
uv sync
uv run pytest
```

Most tests run against small binary fixtures in `tests/fixtures/`, generated
by a .NET console program (`tests/fixtures/generate/`) using the real LiteDB
4.1.4 engine. Regenerating those fixtures requires a .NET 8 SDK; see
`tests/fixtures/README.md` for details. A separate integration test reads a
real Playnite library if one exists at `~/projects/games.db`, and is skipped
otherwise.
