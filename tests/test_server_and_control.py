"""Integration tests for HTTP server, SSE, pause/resume/stop/restart, and thread safety."""

import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from typing import Any

from server import create_server


class TestServerAndControl(unittest.TestCase):
    """Tests simulation control lifecycle, concurrency safety, and HTTP/SSE API."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "test.db")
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
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._srv_thread = threading.Thread(
            target=self.server.serve_forever, daemon=True
        )
        self._srv_thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._srv_thread.join(timeout=2.0)
        self._tmp.cleanup()

    def _request_json(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> tuple[int, dict[str, Any]]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(
            f"{self.base_url}{path}", data=data, headers=headers, method=method
        )
        try:
            with self._opener.open(req, timeout=5.0) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            try:
                return err.code, json.loads(err.read().decode("utf-8"))
            finally:
                err.close()

    def test_static_page_and_sse_stream(self) -> None:
        """Root serves web/index.html and /api/stream emits SSE JSON."""
        with self._opener.open(f"{self.base_url}/", timeout=5.0) as resp:
            html = resp.read().decode("utf-8")
        self.assertIn("SnakeMind AI", html)
        self.assertIn("arena-canvas", html)

        # Path traversal outside web/ must be blocked.
        status, _ = self._request_json("GET", "/../server.py")
        self.assertIn(status, (403, 404))

        # SSE stream returns initial data frame cleanly.
        with self._opener.open(f"{self.base_url}/api/stream", timeout=5.0) as sse:
            first_line = sse.readline().decode("utf-8").strip()
        self.assertTrue(first_line.startswith("data: "))
        payload = json.loads(first_line[6:])
        self.assertIn("state", payload)

    def test_pause_resume_stop_restart_and_step(self) -> None:
        """FR-30..FR-34: Start, Pause (exact state), Resume, Stop, Step, Restart."""
        status, new_res = self._request_json(
            "POST",
            "/api/new",
            {
                "width": 10,
                "height": 10,
                "seed": 77,
                "algorithm": "bfs",
                "speed_ms": 20,
                "max_steps": 200,
            },
        )
        self.assertEqual(status, 200)
        initial_state = new_res["state"]

        # Step advances exactly one move.
        status, stepped = self._request_json("POST", "/api/step", {})
        self.assertEqual(status, 200)
        self.assertEqual(stepped["state"]["steps"], 1)

        # Start, let it advance, then Pause and verify state freezes completely.
        self._request_json("POST", "/api/start", {})
        time.sleep(0.12)
        _, paused = self._request_json("POST", "/api/pause", {})
        self.assertTrue(paused["paused"])
        frozen_steps = paused["state"]["steps"]
        frozen_snake = paused["state"]["snake"]
        time.sleep(0.12)
        _, still_paused = self._request_json("GET", "/api/state")
        self.assertEqual(still_paused["state"]["steps"], frozen_steps)
        self.assertEqual(still_paused["state"]["snake"], frozen_snake)

        # Resume continues from frozen state.
        _, resumed = self._request_json("POST", "/api/resume", {})
        self.assertFalse(resumed["paused"])
        time.sleep(0.12)
        _, later = self._request_json("GET", "/api/state")
        self.assertGreater(later["state"]["steps"], frozen_steps)

        # Speed change while running (FR-36) succeeds.
        status, cfg_res = self._request_json("POST", "/api/config", {"speed_ms": 15})
        self.assertEqual(status, 200)
        self.assertEqual(cfg_res["speed_ms"], 15)

        # Stop terminates loop immediately and safely.
        _, stopped = self._request_json("POST", "/api/stop", {})
        self.assertFalse(stopped["running"])
        self.assertIsNone(self.controller.active_thread)

        # Restart restores exact initial config and seed.
        _, restarted = self._request_json("POST", "/api/restart", {})
        self.assertEqual(restarted["state"], initial_state)

    def test_no_duplicate_simulation_loops_under_concurrent_starts(self) -> None:
        """FR-35: Rapid concurrent Start calls never create more than one sim thread."""
        self._request_json(
            "POST",
            "/api/new",
            {"width": 12, "height": 12, "seed": 5, "speed_ms": 20},
        )
        barrier = threading.Barrier(8)
        threads = []

        def spam_start() -> None:
            barrier.wait()
            self.controller.start()

        for _ in range(8):
            t = threading.Thread(target=spam_start)
            threads.append(t)
            t.start()
        for t in threads:
            t.join(timeout=2.0)

        sim_threads = [
            th for th in threading.enumerate() if th.name.startswith("sim-") and th.is_alive()
        ]
        self.assertLessEqual(len(sim_threads), 1)
        self.controller.stop()

    def test_place_validation_and_finished_game_persistence(self) -> None:
        """FR-08 & FR-54: /api/place validates placements and finished games save to SQLite."""
        self._request_json(
            "POST",
            "/api/new",
            {
                "width": 6,
                "height": 6,
                "seed": 12,
                "algorithm": "astar",
                "mode": "manual",
                "snake": [[4, 3], [3, 3]],
                "direction": "RIGHT",
                "food": [[0, 0]],
                "obstacles": [],
            },
        )
        # Invalid placement: food on snake -> 400.
        bad_status, bad_body = self._request_json(
            "POST", "/api/place", {"type": "food", "x": 4, "y": 3}
        )
        self.assertEqual(bad_status, 400)
        self.assertIn("error", bad_body)

        # Valid obstacle placement -> 200.
        ok_status, _ = self._request_json(
            "POST", "/api/place", {"type": "obstacle", "x": 1, "y": 1}
        )
        self.assertEqual(ok_status, 200)

        # Two steps RIGHT hits wall at x=6 and ends game, saving to SQLite.
        self._request_json("POST", "/api/step", {"direction": "RIGHT"})
        _, final_res = self._request_json("POST", "/api/step", {"direction": "RIGHT"})
        self.assertTrue(final_res["state"]["game_over"])
        self.assertIsNotNone(final_res["saved_game_id"])

        _, history = self._request_json("GET", "/api/history")
        self.assertEqual(history["total"], 1)
        self.assertEqual(history["games"][0]["result"], "wall_collision")

    def test_search_node_info_includes_ghf_parent_and_order(self) -> None:
        """FR-42 & FR-43: /api/step includes per-node g, h, f, parent, and order."""
        self._request_json(
            "POST",
            "/api/new",
            {
                "width": 6,
                "height": 6,
                "seed": 1,
                "algorithm": "astar",
                "mode": "ai",
                "snake": [[1, 2], [0, 2]],
                "direction": "RIGHT",
                "food": [[4, 2]],
                "obstacles": [],
            },
        )
        status, stepped = self._request_json("POST", "/api/step", {})
        self.assertEqual(status, 200)
        last_search = stepped["last_search"]
        self.assertIsNotNone(last_search)
        node_info = last_search["node_info"]
        # Start node (1, 2) was expanded first with g=0, h=3, f=3, parent=None, order=1.
        start_meta = node_info["1,2"]
        self.assertEqual(start_meta["g"], 0.0)
        self.assertEqual(start_meta["h"], 3.0)
        self.assertEqual(start_meta["f"], 3.0)
        self.assertIsNone(start_meta["parent"])
        self.assertEqual(start_meta["order"], 1)
        # Goal (4, 2) has parent and order set.
        goal_meta = node_info["4,2"]
        self.assertEqual(goal_meta["g"], 3.0)
        self.assertEqual(goal_meta["h"], 0.0)
        self.assertEqual(goal_meta["f"], 3.0)
        self.assertEqual(goal_meta["parent"], [3, 2])
        self.assertIsNotNone(goal_meta["order"])

        # Switch to BFS and step once; verify g, parent, and order are populated.
        self._request_json("POST", "/api/config", {"algorithm": "bfs"})
        _, bfs_stepped = self._request_json("POST", "/api/step", {})
        bfs_info = bfs_stepped["last_search"]["node_info"]
        self.assertEqual(bfs_info["2,2"]["g"], 0.0)
        self.assertEqual(bfs_info["2,2"]["order"], 1)
        self.assertEqual(bfs_info["3,2"]["g"], 1.0)
        self.assertEqual(bfs_info["3,2"]["parent"], [2, 2])


if __name__ == "__main__":
    unittest.main()
