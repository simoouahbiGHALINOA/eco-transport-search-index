# Architecture

## Data model

`Route`, `Stop`, and `Shipment` are validated immutable record types sharing normalized fields:
identifier, name, description, origin, destination, status, mode, and tags. They are stored in one
SQLite table, keyed by identifier, with a constrained entity kind. Re-indexing an identifier is an
intentional upsert.

## Search

Search applies supplied filters in SQLite, then ranks candidate records in Python. Token matching
uses Unicode-aware case folding. Name matches weigh 3, tag matches weigh 2, and descriptive and
operational fields weigh 1 and 1.5 respectively; phrase and full-query coverage add bonuses. Results
are ordered by descending score and then case-insensitive identifier for stable ties. An empty query
returns all records matching the filters.

## Operations and boundaries

The package uses only the Python standard library. The CLI operates on a local SQLite database;
there is no network service, external data feed, or distributed consistency layer. The static
GitHub Pages site documents the package and does not expose database contents.
