"""Demonstrate indexing and searching local transport data."""

import argparse
import json

from . import Route, Shipment, Stop, TransportSearchIndex


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="transport-search.sqlite", help="SQLite database path")
    parser.add_argument("query", nargs="?", default="coastal", help="search terms")
    args = parser.parse_args()

    index = TransportSearchIndex(args.db)
    if index.count() == 0:
        index.index(Route("route-1", "Coastal express", origin="Portland", destination="Seattle",
                          status="active", mode="rail", tags=("daily",)))
        index.index(Stop("stop-1", "Seattle Central", description="Downtown station",
                         origin="Seattle", status="open", mode="rail"))
        index.index(Shipment("shipment-1", "Coastal produce", origin="Portland",
                             destination="Seattle", status="in_transit", mode="truck"))
    print(json.dumps(
        [{"id": item.record.identifier, "kind": item.record.kind, "name": item.record.name,
          "score": item.score} for item in index.search(args.query)],
        indent=2,
    ))


if __name__ == "__main__":
    main()
