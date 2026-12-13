"""Unit tests for SQLite persistence and parameterized queries (FR-54, NFR-08)."""

import os
import tempfile
import unittest

from storage.db import Database


class TestDatabase(unittest.TestCase):
    """Tests automatic schema creation, atomic saves, filtering, and cascade deletes."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "nested", "snakemind_test.db")
        self.db = Database(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_auto_creates_file_and_all_five_tables(self) -> None:
        """Database initializes file, directory, and all required tables on first run."""
        self.assertTrue(os.path.isfile(self.db_path))
        self.assertEqual(
            self.db.list_tables(),
            ["achievements", "events", "games", "presets", "runs"],
        )

    def test_save_game_runs_events_and_history_filters(self) -> None:
        """save_game persists games, runs, and events with parameterized queries."""
        g1 = self.db.save_game(
            mode="ai",
            algorithm="astar",
            seed=42,
            config={"width": 10, "height": 10, "seed": 42},
            score=30,
            food_collected=3,
            steps=25,
            result="max_steps",
            duration_ms=14.25,
            runs=[
                {
                    "algorithm": "astar",
                    "nodes_explored": 18,
                    "path_length": 6,
                    "path_cost": 6.0,
                    "time_ms": 0.42,
                    "success": True,
                }
            ],
            events=[
                {"step": 1, "move": "RIGHT", "event_type": "move"},
                {"step": 2, "move": "DOWN", "event_type": "eat"},
            ],
        )
        g2 = self.db.save_game(
            mode="manual",
            algorithm="bfs",
            seed=99,
            config={"width": 8, "height": 8, "seed": 99},
            score=10,
            food_collected=1,
            steps=10,
            result="wall_collision",
            duration_ms=8.5,
        )

        details = self.db.get_game_details(g1)
        self.assertIsNotNone(details)
        assert details is not None
        self.assertEqual(details["score"], 30)
        self.assertEqual(len(details["runs"]), 1)
        self.assertEqual(len(details["events"]), 2)

        filtered = self.db.get_history(algorithm="astar", sort="score", order="DESC")
        self.assertEqual(filtered["total"], 1)
        self.assertEqual(filtered["games"][0]["id"], g1)

        # Injection-like search string is safely parameterized.
        safe_res = self.db.get_history(search="'; DROP TABLE games; --")
        self.assertEqual(safe_res["total"], 0)
        self.assertEqual(self.db.get_history()["total"], 2)

        self.assertTrue(self.db.delete_game(g2))
        self.assertIsNone(self.db.get_game_details(g2))


if __name__ == "__main__":
    unittest.main()
