"""Integration tests for Stage 7 Level Editor API and SQLite presets (FR-44, FR-45)."""

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from typing import Any

from server import create_server


class TestEditorAndPresets(unittest.TestCase):
    """Tests /api/place editor actions, instant validation, and /api/presets CRUD."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "editor_test.db")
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
            with self._opener.open(req, timeout=5.0) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            try:
                return err.code, json.loads(err.read().decode("utf-8"))
            finally:
                err.close()

    def test_editor_place_move_rotate_erase_and_validation(self) -> None:
        """FR-44 & FR-08: Place, drag-move, rotate, erase, clear, and reject invalid cells."""
        self._req(
            "POST",
            "/api/new",
            {
                "width": 8,
                "height": 8,
                "seed": 1,
                "snake": [[3, 3]],
                "direction": "UP",
                "food": [[5, 5]],
                "obstacles": [[2, 2]],
            },
        )

        # Reject food on snake, food on wall, wall on snake, wall on food.
        for bad_payload in (
            {"type": "food", "x": 3, "y": 3},
            {"type": "food", "x": 2, "y": 2},
            {"type": "wall", "x": 3, "y": 3},
            {"type": "wall", "x": 5, "y": 5},
        ):
            status, body = self._req("POST", "/api/place", bad_payload)
            self.assertEqual(status, 400)
            self.assertIn("error", body)

        # Rotate head clockwise: UP -> RIGHT -> DOWN.
        _, r1 = self._req("POST", "/api/place", {"type": "rotate_head"})
        self.assertEqual(r1["state"]["direction"], "RIGHT")
        _, r2 = self._req("POST", "/api/place", {"type": "rotate_head"})
        self.assertEqual(r2["state"]["direction"], "DOWN")

        # Drag-move food to invalid wall cell fails atomically (original food stays).
        bad_move, _ = self._req(
            "POST",
            "/api/place",
            {"type": "move_food", "from_x": 5, "from_y": 5, "to_x": 2, "to_y": 2},
        )
        self.assertEqual(bad_move, 400)
        _, after_bad = self._req("GET", "/api/state")
        self.assertIn([5, 5], after_bad["state"]["food"])

        # Drag-move food and snake head to valid cells succeed.
        ok_food, f_res = self._req(
            "POST",
            "/api/place",
            {"type": "move_food", "from_x": 5, "from_y": 5, "to_x": 6, "to_y": 6},
        )
        self.assertEqual(ok_food, 200)
        self.assertEqual(f_res["state"]["food"], [[6, 6]])

        ok_snake, s_res = self._req(
            "POST",
            "/api/place",
            {"type": "move_snake", "to_x": 1, "to_y": 1},
        )
        self.assertEqual(ok_snake, 200)
        self.assertEqual(s_res["state"]["snake"], [[1, 1]])

        # Erase wall and clear board.
        _, erased = self._req("POST", "/api/place", {"type": "erase", "x": 2, "y": 2})
        self.assertEqual(erased["state"]["obstacles"], [])

        _, cleared = self._req("POST", "/api/place", {"type": "clear"})
        self.assertEqual(cleared["state"]["obstacles"], [])
        self.assertEqual(cleared["state"]["food"], [])

    def test_save_load_and_delete_presets(self) -> None:
        """FR-45: Save, list, load, and delete custom Level Editor presets in SQLite."""
        self._req(
            "POST",
            "/api/new",
            {
                "width": 10,
                "height": 8,
                "seed": 314,
                "snake": [[2, 2], [1, 2]],
                "direction": "RIGHT",
                "food": [[7, 4]],
                "obstacles": [[4, 1], [4, 2], [4, 3]],
            },
        )

        # Empty preset name is rejected.
        bad_status, _ = self._req("POST", "/api/presets", {"name": "   "})
        self.assertEqual(bad_status, 400)

        # Save preset.
        save_status, save_body = self._req("POST", "/api/presets", {"name": "Barrier Maze"})
        self.assertEqual(save_status, 200)
        preset_id = save_body["preset"]["id"]

        # List presets.
        list_status, list_body = self._req("GET", "/api/presets")
        self.assertEqual(list_status, 200)
        self.assertEqual(len(list_body["presets"]), 1)
        self.assertEqual(list_body["presets"][0]["name"], "Barrier Maze")

        # Change to another board, then load the saved preset back.
        self._req("POST", "/api/new", {"width": 6, "height": 6, "seed": 9})
        load_status, loaded = self._req("POST", "/api/presets/load", {"id": preset_id})
        self.assertEqual(load_status, 200)
        self.assertEqual(loaded["state"]["width"], 10)
        self.assertEqual(loaded["state"]["height"], 8)
        self.assertEqual(loaded["state"]["food"], [[7, 4]])
        self.assertEqual(len(loaded["state"]["obstacles"]), 3)

        # Delete preset.
        del_status, del_body = self._req("POST", "/api/presets/delete", {"id": preset_id})
        self.assertEqual(del_status, 200)
        self.assertTrue(del_body["deleted"])
        _, after_del = self._req("GET", "/api/presets")
        self.assertEqual(after_del["presets"], [])


if __name__ == "__main__":
    unittest.main()
