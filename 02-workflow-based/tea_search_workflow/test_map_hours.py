import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import check_map_hours as maps


class MapHoursTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.source = Path(self.temp.name) / "final_results.json"
        self.candidate = {
            "candidate_id": "place_001",
            "name": "Test Tea",
            "address": "Test Address",
            "fit": {
                "supported": 1,
                "contradicted": 0,
                "unknown": 7,
            },
            "collection_status": "pending",
        }

        self.source.write_text(
            json.dumps({"candidates": [self.candidate]}),
            encoding="utf-8",
        )
        self.original = self.source.read_bytes()

        self.links_path = self.source.with_name(
            "final_results.google_place_links.json"
        )
        self.links = {
            "source_file": str(self.source.resolve()),
            "links": {
                "place_001": {
                    "identity": maps.candidate_identity(self.candidate),
                    "place_id": "fake-google-id",
                },
            },
        }
        maps.save_links(self.links_path, self.links)
        self.original_links = self.links_path.read_bytes()

    def run_linked(self, response=None, error=None):
        output = io.StringIO()

        # 실수로 실제 API를 호출하지 못하게 막고 가짜 응답으로 검사
        with (
            patch.object(
                maps,
                "request_google",
                side_effect=AssertionError("Real API call forbidden"),
            ),
            patch.object(maps, "search_places") as search,
            patch.object(
                maps,
                "get_hours",
                return_value=response,
                side_effect=error,
            ) as details,
            patch("builtins.input") as prompt,
            patch.dict(os.environ, {"GOOGLE_MAPS_API_KEY": "fake"}),
            patch.object(
                sys,
                "argv",
                ["check_map_hours", str(self.source), "--linked-only"],
            ),
            redirect_stdout(output),
        ):
            maps.main()
            search.assert_not_called()
            prompt.assert_not_called()

        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertEqual(
            self.links_path.read_bytes(), self.original_links
        )
        return details, output.getvalue()

    def test_saved_id_skips_search(self):
        details, output = self.run_linked({
            "displayName": {"text": "Test Tea"},
            "regularOpeningHours": {
                "weekdayDescriptions": ["Monday: 10:00-20:00"]
            },
        })
        details.assert_called_once_with("fake-google-id")
        self.assertIn("Monday: 10:00-20:00", output)

    def test_missing_hours(self):
        details, output = self.run_linked({
            "displayName": {"text": "Test Tea"},
        })
        details.assert_called_once()
        self.assertIn("null", output)

    def test_api_failure_preserves_files(self):
        details, output = self.run_linked(
            error=RuntimeError("simulated failure")
        )
        details.assert_called_once()
        self.assertIn("조회 실패: 1", output)

    def test_unlinked_candidate_skips_api(self):
        self.links["links"] = {}
        maps.save_links(self.links_path, self.links)
        self.original_links = self.links_path.read_bytes()

        details, _ = self.run_linked()
        details.assert_not_called()

    def test_changed_candidate_is_not_reused(self):
        changed = deepcopy(self.candidate)
        changed["address"] = "Different Branch"
        self.assertIsNone(
            maps.get_linked_place_id(self.links, changed)
        )

    def test_different_result_file_is_rejected(self):
        with self.assertRaises(ValueError):
            maps.load_links(
                self.links_path,
                self.source.with_name("another_result.json"),
            )


if __name__ == "__main__":
    unittest.main()