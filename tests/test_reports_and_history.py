"""Integration tests for Stage 9 History, Replay, Analytics, Leaderboard & Reports (FR-55..FR-58)."""

import csv
import io
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from typing import Any

from server import create_server


class TestReportsAndHistory(unittest.TestCase):
    """Tests empty analytics, history pagination/filtering/delete, replay, leaderboard, CSV."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "stage9_test.db")
        self.web_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web"
        )
        self.server, self.controller, self.db = create_server(
            host="127.0.0.1",
            port=0,
            db_path=self.db_path,
            web_dir=self.web_dir,
            quiet=True,
        )
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._srv_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._srv_thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._srv_thread.join(timeout=2.0)
        self._tmp.cleanup()

    def _req(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> tuple[int, str]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(
            f"{self.base_url}{path}", data=data, headers=headers, method=method
        )
        try:
            with self._opener.open(req, timeout=5.0) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as err:
            try:
                return err.code, err.read().decode("utf-8")
            finally:
                err.close()

    def test_analytics_on_empty_database(self) -> None:
        """FR-55+: Empty SQLite database returns zeroed analytics without errors."""
        status, raw = self._req("GET", "/api/analytics")
        self.assertEqual(status, 200)
        data = json.loads(raw)
        self.assertEqual(data["total_games"], 0)
        self.assertEqual(data["win_rate"], 0.0)
        self.assertEqual(data["best_score"], 0)
        self.assertIsNone(data["best_algorithm"])
        self.assertEqual(data["avg_nodes_explored"], 0.0)
        self.assertEqual(data["per_algorithm"], [])
        self.assertEqual(data["games_over_time"], [])

    def test_pagination_filtering_deletion_replay_leaderboard_and_csv(self) -> None:
        """FR-55..FR-58: Full Stage 9 flow from stored games to replay, leaderboard, and CSV."""
        g1 = self.db.save_game(
            mode="ai",
            algorithm="astar",
            seed=10,
            config={"width": 8, "height": 8, "seed": 10},
            score=40,
            food_collected=4,
            steps=2,
            result="won",
            duration_ms=5.0,
            runs=[{"algorithm": "astar", "nodes_explored": 12, "path_length": 4, "path_cost": 4.0, "time_ms": 0.3, "success": True}],
            events=[{"step": 1, "move": "RIGHT", "event_type": "move"}, {"step": 2, "move": "DOWN", "event_type": "eat"}],
        )
        g2 = self.db.save_game(
            mode="manual",
            algorithm="bfs",
            seed=20,
            config={"width": 8, "height": 8, "seed": 20},
            score=10,
            food_collected=1,
            steps=5,
            result="wall_collision",
            duration_ms=9.0,
        )
        g3 = self.db.save_game(
            mode="ai",
            algorithm="dfs",
            seed=30,
            config={"width": 8, "height": 8, "seed": 30},
            score=20,
            food_collected=2,
            steps=8,
            result="max_steps",
            duration_ms=7.0,
        )

        # Pagination + sorting by score DESC.
        s_p1, raw_p1 = self._req("GET", "/api/history?limit=2&offset=0&sort=score&order=DESC")
        self.assertEqual(s_p1, 200)
        p1 = json.loads(raw_p1)
        self.assertEqual(p1["total"], 3)
        self.assertEqual(len(p1["games"]), 2)
        self.assertEqual(p1["games"][0]["id"], g1)

        # Filtering by mode=manual.
        _, raw_filt = self._req("GET", "/api/history?mode=manual")
        filt = json.loads(raw_filt)
        self.assertEqual(filt["total"], 1)
        self.assertEqual(filt["games"][0]["id"], g2)

        # Replay endpoint reconstructs frames.
        s_rep, raw_rep = self._req("GET", f"/api/replay/{g1}")
        self.assertEqual(s_rep, 200)
        rep = json.loads(raw_rep)
        self.assertEqual(len(rep["frames"]), 3)
        self.assertEqual(rep["initial_board"]["width"], 8)

        # Leaderboard returns all 5 rankings.
        s_lb, raw_lb = self._req("GET", "/api/leaderboard")
        self.assertEqual(s_lb, 200)
        lb = json.loads(raw_lb)
        for key in ("highest_score", "most_food", "longest_survival", "best_algorithm", "human_vs_ai"):
            self.assertIn(key, lb)
            self.assertGreater(len(lb[key]), 0)

        # CSV export parses cleanly with csv.reader.
        s_csv, raw_csv = self._req("GET", "/api/export.csv")
        self.assertEqual(s_csv, 200)
        rows = list(csv.reader(io.StringIO(raw_csv)))
        self.assertEqual(rows[0][0], "id")
        self.assertEqual(len(rows), 4)  # header + 3 games

        # Printable HTML report contains print CSS and real totals.
        s_html, raw_html = self._req("GET", "/api/report.html")
        self.assertEqual(s_html, 200)
        self.assertIn("@media print", raw_html)
        self.assertIn("SnakeMind AI", raw_html)

        # Delete g3 via DELETE /api/history/<id>.
        s_del, _ = self._req("DELETE", f"/api/history/{g3}")
        self.assertEqual(s_del, 200)
        s_missing, _ = self._req("GET", f"/api/replay/{g3}")
        self.assertEqual(s_missing, 404)


if __name__ == "__main__":
    unittest.main()
