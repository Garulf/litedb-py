"""Public read-only facade over a LiteDB v4 file."""
from __future__ import annotations

import os

from .engine import CollectionInfo, LiteFile, decode_index_key
from .errors import NotALiteDbFile
from .pages import PAGE_SIZE


class Collection:
    def __init__(self, file: LiteFile, info: CollectionInfo):
        self._file = file
        self._info = info

    def __len__(self) -> int:
        return self._info.document_count

    def __iter__(self):
        for node in self._file.iter_pk_nodes(self._info):
            yield self._file.read_document(node.data_block)

    def find_by_id(self, value):
        for node in self._file.iter_pk_nodes(self._info):
            if decode_index_key(node.key_type, node.key_bytes) == value:
                return self._file.read_document(node.data_block)
        return None


class LiteDatabase:
    def __init__(self, path: "str | os.PathLike"):
        with open(path, "rb") as handle:
            data = handle.read()
        if len(data) < PAGE_SIZE:
            raise NotALiteDbFile("file smaller than one LiteDB page")
        self._file = LiteFile(data)

    @property
    def collections(self) -> list:
        return list(self._file.header.collections)

    def __getitem__(self, name: str) -> Collection:
        if name not in self._file.header.collections:
            raise KeyError(name)
        return Collection(self._file, self._file.collection(name))

    def collection(self, name: str) -> Collection:
        return self[name]

    def close(self) -> None:
        pass

    def __enter__(self) -> "LiteDatabase":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
