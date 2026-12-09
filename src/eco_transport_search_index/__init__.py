"""Searchable transport routes, stops, and shipments."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Literal

DocumentKind = Literal["route", "stop", "shipment"]
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True)
class TransportRecord:
    """A normalized route, stop, or shipment document."""

    identifier: str
    name: str
    description: str = ""
    origin: str = ""
    destination: str = ""
    status: str = ""
    mode: str = ""
    tags: tuple[str, ...] = ()
    KIND: ClassVar[DocumentKind]

    def __post_init__(self) -> None:
        if not self.identifier.strip():
            raise ValueError("identifier must not be empty")
        if not self.name.strip():
            raise ValueError("name must not be empty")
        if any(not isinstance(tag, str) or not tag.strip() for tag in self.tags):
            raise ValueError("tags must contain non-empty strings")

    @property
    def kind(self) -> DocumentKind:
        return self.KIND


@dataclass(frozen=True)
class Route(TransportRecord):
    KIND: ClassVar[DocumentKind] = "route"


@dataclass(frozen=True)
class Stop(TransportRecord):
    KIND: ClassVar[DocumentKind] = "stop"


@dataclass(frozen=True)
class Shipment(TransportRecord):
    KIND: ClassVar[DocumentKind] = "shipment"


@dataclass(frozen=True)
class SearchResult:
    record: TransportRecord
    score: float


class TransportSearchIndex:
    """A small SQLite-backed transport index with deterministic ranked search."""

    def __init__(self, database: str | Path) -> None:
        self.database = str(database)
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    identifier TEXT PRIMARY KEY,
                    kind TEXT NOT NULL CHECK (kind IN ('route', 'stop', 'shipment')),
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    origin TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    status TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    tags TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS documents_filters "
                "ON documents(kind, origin, destination, status)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def index(self, record: TransportRecord) -> None:
        """Insert or replace a route, stop, or shipment by its identifier."""
        if not isinstance(record, TransportRecord):
            raise TypeError("record must be a TransportRecord")
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                INSERT INTO documents
                    (identifier, kind, name, description, origin, destination, status, mode, tags)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(identifier) DO UPDATE SET
                    kind=excluded.kind, name=excluded.name, description=excluded.description,
                    origin=excluded.origin, destination=excluded.destination,
                    status=excluded.status, mode=excluded.mode, tags=excluded.tags
                """,
                (
                    record.identifier,
                    record.kind,
                    record.name,
                    record.description,
                    record.origin,
                    record.destination,
                    record.status,
                    record.mode,
                    json.dumps(record.tags, ensure_ascii=False),
                ),
            )

    def search(
        self,
        query: str = "",
        *,
        kind: DocumentKind | None = None,
        origin: str | None = None,
        destination: str | None = None,
        status: str | None = None,
        mode: str | None = None,
        limit: int = 20,
    ) -> list[SearchResult]:
        """Return matching records ranked by weighted token overlap."""
        if limit < 1:
            raise ValueError("limit must be positive")
        if kind is not None and kind not in ("route", "stop", "shipment"):
            raise ValueError(f"unsupported document kind: {kind}")
        filters = {"kind": kind, "origin": origin, "destination": destination,
                   "status": status, "mode": mode}
        where = []
        values: list[str] = []
        for field, value in filters.items():
            if value is not None:
                where.append(f"lower({field}) = lower(?)")
                values.append(value.strip())
        sql = "SELECT * FROM documents"
        if where:
            sql += " WHERE " + " AND ".join(where)
        with closing(self._connect()) as connection, connection:
            rows = connection.execute(sql, values).fetchall()
        terms = _tokens(query)
        ranked: list[SearchResult] = []
        for row in rows:
            record = _record_from_row(row)
            score = _score(record, terms, query.casefold().strip())
            if not terms or score > 0:
                ranked.append(SearchResult(record, score))
        ranked.sort(key=lambda result: (-result.score, result.record.identifier.casefold()))
        return ranked[:limit]

    def count(self) -> int:
        """Return the number of indexed documents."""
        with closing(self._connect()) as connection, connection:
            return int(connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0])


def _tokens(text: str) -> set[str]:
    return {match.group(0).casefold() for match in _TOKEN_RE.finditer(text)}


def _score(record: TransportRecord, query_terms: set[str], query: str) -> float:
    if not query_terms:
        return 0.0
    fields = (
        (record.name, 3.0),
        (" ".join(record.tags), 2.0),
        (record.description, 1.0),
        (f"{record.origin} {record.destination} {record.status} {record.mode}", 1.5),
    )
    score = 0.0
    matched: set[str] = set()
    for text, weight in fields:
        field_terms = _tokens(text)
        overlap = query_terms & field_terms
        score += len(overlap) * weight
        matched.update(overlap)
        if query and query in text.casefold():
            score += weight * 1.5
    if matched == query_terms:
        score += 2.0
    return score


def _record_from_row(row: sqlite3.Row) -> TransportRecord:
    record_class = {"route": Route, "stop": Stop, "shipment": Shipment}[row["kind"]]
    return record_class(
        identifier=row["identifier"],
        name=row["name"],
        description=row["description"],
        origin=row["origin"],
        destination=row["destination"],
        status=row["status"],
        mode=row["mode"],
        tags=tuple(json.loads(row["tags"])),
    )


__all__ = [
    "DocumentKind",
    "Route",
    "SearchResult",
    "Shipment",
    "Stop",
    "TransportRecord",
    "TransportSearchIndex",
]
