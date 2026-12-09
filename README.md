# eco-transport-search-index

SQLite-backed searchable catalog for transport routes, stops, and shipments. Supports weighted,
deterministic text ranking plus exact filters by entity type, origin, destination, status, and mode.

## Install and run

Requires Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m eco_transport_search_index --db transport.sqlite coastal
```

The CLI seeds a few sample records in a new database. Library users can construct `Route`, `Stop`,
or `Shipment` records, call `TransportSearchIndex.index(record)`, and retrieve ranked `SearchResult`
objects with `search(query, kind=..., origin=..., destination=..., status=..., mode=..., limit=...)`.
Indexing the same identifier updates that record. An empty query returns records in deterministic
identifier order after applying filters.

## Development

```powershell
python -m unittest discover -s tests -v
ruff check .
python -m compileall -q src tests
python -m pip wheel --no-deps . -w dist
```

See [architecture](docs/architecture.md) for the data model and ranking details.
