"""Unit and integration tests for Stage 10 Achievements and AI Lab endpoint."""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from typing import Any

from server import create_server


class TestAchievementsAndLab(unittest.TestCase):
    """Tests SQLite achievement unlocking, leaderboard exposure, and /api/lab/run."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "stage10_test.db")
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
    ) -> tuple[int, dict[str, Any]]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(
            f"{self.base_url}{path}", data=data, headers=headers, method=method
        )
        try:
            with self._opener.open(req, timeout=10.0) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            try:
                return err.code, json.loads(err.read().decode("utf-8"))
            finally:
                err.close()

    def test_achievements_unlock_on_win_race_and_food_milestone(self) -> None:
        """All three achievements unlock cleanly once and appear in SQLite & leaderboard."""
        # 1. First Win via winning a non-respawning single-food game.
        self._req(
            "POST",
            "/api/new",
            {
                "width": 6,
                "height": 6,
                "seed": 1,
                "mode": "manual",
                "respawn_food": False,
                "snake": [[2, 2], [1, 2]],
                "direction": "RIGHT",
                "food": [[3, 2]],
                "obstacles": [],
            },
        )
        _, stepped = self._req("POST", "/api/step", {"direction": "RIGHT"})
        self.assertTrue(stepped["state"]["won"])
        names = [a["name"] for a in stepped["achievements"]]
        self.assertIn("First Win", names)

        # Duplicate unlock call is idempotent.
        self.assertIsNone(self.db.unlock_achievement("First Win"))

        # 2. A* Beats BFS via /api/race with open grid where A* explores fewer nodes.
        s_race, race_res = self._req(
            "POST",
            "/api/race",
            {
                "algorithms": ["bfs", "astar"],
                "width": 12,
                "height": 12,
                "max_steps": 40,
                "seed": 42,
            },
        )
        self.assertEqual(s_race, 200)
        race_names = [a["name"] for a in race_res["achievements"]]
        self.assertIn("A* Beats BFS", race_names)

        # 3. 50 Food milestone via cumulative saved games triggering a finishing game.
        self.db.save_game(
            mode="ai",
            algorithm="astar",
            seed=9,
            config={"width": 6, "height": 6},
            score=500,
            food_collected=50,
            steps=80,
            result="max_steps",
            duration_ms=10.0,
        )
        self._req(
            "POST",
            "/api/new",
            {
                "width": 6,
                "height": 6,
                "seed": 2,
                "mode": "manual",
                "max_steps": 1,
                "snake": [[2, 2], [1, 2]],
                "direction": "RIGHT",
                "food": [[5, 5]],
                "obstacles": [],
            },
        )
        self._req("POST", "/api/step", {"direction": "RIGHT"})

        s_lb, lb = self._req("GET", "/api/leaderboard")
        self.assertEqual(s_lb, 200)
        lb_names = {a["name"] for a in lb["achievements"]}
        self.assertEqual(lb_names, {"First Win", "A* Beats BFS", "50 Food"})

    def test_ai_lab_run_once_does_not_mutate_board(self) -> None:
        """/api/lab/run executes genuine search without advancing game steps."""
        self._req("POST", "/api/new", {"width": 8, "height": 8, "seed": 7})
        _, before = self._req("GET", "/api/state")
        s_lab, lab = self._req("POST", "/api/lab/run", {"algorithm": "bfs"})
        self.assertEqual(s_lab, 200)
        self.assertTrue(lab["search"]["success"])
        self.assertGreater(lab["search"]["nodes_explored"], 0)
        _, after = self._req("GET", "/api/state")
        self.assertEqual(before["state"], after["state"])


if __name__ == "__main__":
    unittest.main()
