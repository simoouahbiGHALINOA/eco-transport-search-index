import tempfile
import unittest
from pathlib import Path

from eco_transport_search_index import Route, Shipment, Stop, TransportSearchIndex


class TransportSearchIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.index = TransportSearchIndex(Path(self.directory.name) / "transport.sqlite")
        self.index.index(
            Route(
                "r-1", "Coastal express", "Fast passenger service",
                "Portland", "Seattle", "active", "rail", ("coastal", "daily"),
            )
        )
        self.index.index(
            Stop("s-1", "Seattle Central", "Downtown rail station", "Seattle", status="open")
        )
        self.index.index(
            Shipment(
                "sh-1", "Coastal medical shipment", "Temperature controlled",
                "Portland", "Seattle", "delayed", "truck", ("priority",),
            )
        )

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_search_ranks_name_matches_and_returns_typed_records(self) -> None:
        results = self.index.search("coastal", limit=3)
        self.assertEqual(["r-1", "sh-1"], [result.record.identifier for result in results])
        self.assertGreater(results[0].score, results[1].score)
        self.assertIsInstance(results[0].record, Route)
        self.assertIsInstance(results[1].record, Shipment)

    def test_filters_combine_case_insensitively(self) -> None:
        results = self.index.search(
            "coastal", kind="shipment", origin="portland", status="DELAYED", mode="truck"
        )
        self.assertEqual(["sh-1"], [result.record.identifier for result in results])
        self.assertEqual([], self.index.search("coastal", destination="Vancouver"))

    def test_empty_query_lists_filtered_records_and_limit_is_checked(self) -> None:
        results = self.index.search("", kind="stop")
        self.assertEqual(["s-1"], [result.record.identifier for result in results])
        with self.assertRaises(ValueError):
            self.index.search("rail", limit=0)

    def test_indexing_replaces_by_identifier_and_persists(self) -> None:
        self.index.index(Route("r-1", "Mountain express", origin="Denver", status="active"))
        reopened = TransportSearchIndex(self.index.database)
        results = reopened.search("mountain", kind="route")
        self.assertEqual(3, reopened.count())
        self.assertEqual("Denver", results[0].record.origin)

    def test_record_requires_identifier_and_name(self) -> None:
        with self.assertRaises(ValueError):
            Stop(" ", "Station")
        with self.assertRaises(ValueError):
            Shipment("sh-2", " ")


if __name__ == "__main__":
    unittest.main()
