"""Integration tests for Stage 8 Race, Benchmark, and AI vs Human Duel (FR-51 to FR-53)."""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from typing import Any

from server import create_server


class TestRaceAndBenchmark(unittest.TestCase):
    """Tests race fairness, seeded reproducibility, benchmark averages, and duel."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "race_test.db")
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
            with self._opener.open(req, timeout=15.0) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            try:
                return err.code, json.loads(err.read().decode("utf-8"))
            finally:
                err.close()

    def _strip_timings(self, race_payload: dict[str, Any]) -> dict[str, Any]:
        """Return race payload copy without non-deterministic wall-clock timings."""
        cleaned = {
            "seed": race_payload["seed"],
            "initial_board": race_payload["initial_board"],
            "results": [],
        }
        for r in race_payload["results"]:
            entry = dict(r)
            entry.pop("time_ms", None)
            entry.pop("total_time_ms", None)
            cleaned["results"].append(entry)
        return cleaned

    def test_race_fairness_and_reproducibility(self) -> None:
        """FR-51: Same seed/board produces identical race metrics and move logs."""
        payload = {
            "algorithms": ["bfs", "dfs", "ucs", "greedy", "astar"],
            "width": 10,
            "height": 10,
            "obstacle_density": 0.1,
            "max_steps": 40,
            "seed": 2026,
        }
        s1, r1 = self._req("POST", "/api/race", payload)
        s2, r2 = self._req("POST", "/api/race", payload)
        self.assertEqual(s1, 200)
        self.assertEqual(s2, 200)
        self.assertEqual(len(r1["results"]), 5)
        self.assertEqual(self._strip_timings(r1), self._strip_timings(r2))
        self.assertIn(r1["winner"], payload["algorithms"])

        for entry in r1["results"]:
            self.assertEqual(len(entry["move_log"]), entry["steps"] + entry["collisions"])
            self.assertGreaterEqual(entry["time_ms"], 0.0)
            self.assertGreater(entry["nodes_explored"], 0)

    def test_race_validation_limits(self) -> None:
        """FR-51: Rejects >5 algorithms, empty list, and unknown algorithm names."""
        too_many, _ = self._req(
            "POST",
            "/api/race",
            {"algorithms": ["bfs", "dfs", "ucs", "greedy", "astar", "random"]},
        )
        self.assertEqual(too_many, 400)
        empty, _ = self._req("POST", "/api/race", {"algorithms": []})
        self.assertEqual(empty, 400)
        unknown, _ = self._req("POST", "/api/race", {"algorithms": ["dijkstra"]})
        self.assertEqual(unknown, 400)

    def test_benchmark_reproducibility_and_validation(self) -> None:
        """FR-53: Benchmark runs seed+0..seed+N-1 reproducibly and validates N."""
        payload = {
            "algorithms": ["bfs", "astar", "random"],
            "n": 4,
            "seed": 500,
            "width": 10,
            "height": 10,
            "obstacle_density": 0.1,
            "max_steps": 35,
        }
        s1, b1 = self._req("POST", "/api/benchmark", payload)
        s2, b2 = self._req("POST", "/api/benchmark", payload)
        self.assertEqual(s1, 200)
        self.assertEqual(s2, 200)
        self.assertEqual(b1["n"], 4)
        self.assertEqual(b1["base_seed"], 500)

        for row1, row2 in zip(b1["results"], b2["results"]):
            for key in (
                "algorithm",
                "games",
                "avg_score",
                "avg_food",
                "avg_steps",
                "survival_rate",
                "collision_rate",
                "avg_nodes_explored",
                "avg_path_length",
                "avg_path_cost",
            ):
                self.assertEqual(row1[key], row2[key])
            self.assertGreaterEqual(row1["avg_time_ms"], 0.0)

        bad_low, _ = self._req("POST", "/api/benchmark", {"algorithms": ["bfs"], "n": 0})
        bad_high, _ = self._req("POST", "/api/benchmark", {"algorithms": ["bfs"], "n": 201})
        self.assertEqual(bad_low, 400)
        self.assertEqual(bad_high, 400)

    def test_duel_identical_seed_and_independent_moves(self) -> None:
        """FR-52: AI vs Human starts on identical seeded boards and steps independently."""
        s_new, duel = self._req(
            "POST",
            "/api/duel/new",
            {"algorithm": "astar", "width": 10, "height": 10, "seed": 88},
        )
        self.assertEqual(s_new, 200)
        self.assertEqual(duel["human"], duel["ai"])

        self._req("POST", "/api/duel/steer", {"direction": "UP"})
        s_tick, ticked = self._req("POST", "/api/duel/tick", {})
        self.assertEqual(s_tick, 200)
        self.assertEqual(ticked["human"]["direction"], "UP")
        self.assertEqual(ticked["human"]["steps"], 1)
        self.assertEqual(ticked["ai"]["steps"], 1)
        self.assertGreater(ticked["ai_nodes"], 0)


if __name__ == "__main__":
    unittest.main()
