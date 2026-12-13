"""HTTP server for SnakeMind AI using Python standard library ThreadingHTTPServer."""

import json
import mimetypes
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from analytics.race import DuelSession, run_benchmark, run_race
from analytics.reports import (
    build_csv_export,
    build_printable_report_html,
    build_replay_payload,
)
from simulation import SimulationController
from storage.db import DEFAULT_DB_PATH, Database

MAX_BODY_BYTES = 1024 * 1024  # 1 MiB safety limit for JSON requests.


class SnakeMindHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer bound to localhost with shared controller and database."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        handler_cls: type[BaseHTTPRequestHandler],
        *,
        controller: SimulationController,
        db: Database,
        web_dir: str,
        quiet: bool = False,
    ) -> None:
        """Store shared runtime dependencies on the server instance."""
        self.controller = controller
        self.db = db
        self.duel = DuelSession()
        self.web_dir = os.path.realpath(web_dir)
        self.quiet = quiet
        super().__init__(server_address, handler_cls)

    def server_close(self) -> None:
        """Stop simulation controller cleanly before closing the server socket."""
        self.controller.shutdown()
        super().server_close()


class SnakeMindHandler(BaseHTTPRequestHandler):
    """Handles JSON API requests, Server-Sent Events, and static web assets."""

    server: SnakeMindHTTPServer
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        """Suppress HTTP access logs when server is running in quiet/test mode."""
        if not self.server.quiet:
            super().log_message(format, *args)

    def do_GET(self) -> None:
        """Dispatch GET routes for API state, history, SSE stream, and web files."""
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/state":
            self._send_json(HTTPStatus.OK, self.server.controller.snapshot())
        elif path == "/api/history":
            self._handle_history(parse_qs(parsed.query))
        elif path == "/api/presets":
            self._send_json(HTTPStatus.OK, {"presets": self.server.db.list_presets()})
        elif path == "/api/duel/state":
            self._send_json(HTTPStatus.OK, self.server.duel.snapshot())
        elif path == "/api/analytics":
            self._send_json(HTTPStatus.OK, self.server.db.get_analytics())
        elif path == "/api/leaderboard":
            board = self.server.db.get_leaderboard()
            board["achievements"] = self.server.db.list_achievements()
            self._send_json(HTTPStatus.OK, board)
        elif path == "/api/achievements":
            self._send_json(
                HTTPStatus.OK, {"achievements": self.server.db.list_achievements()}
            )
        elif path == "/api/export.csv":
            self._send_text(
                HTTPStatus.OK,
                build_csv_export(self.server.db),
                "text/csv; charset=utf-8",
                disposition='attachment; filename="snakemind_report.csv"',
            )
        elif path == "/api/report.html":
            self._send_text(
                HTTPStatus.OK,
                build_printable_report_html(self.server.db),
                "text/html; charset=utf-8",
            )
        elif path.startswith("/api/replay/"):
            self._handle_replay(path)
        elif path == "/api/stream":
            self._handle_stream()
        elif path.startswith("/api/"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
        else:
            self._serve_static(path)

    def do_DELETE(self) -> None:
        """Handle DELETE /api/history/<id> requests."""
        path = urlparse(self.path).path
        if not path.startswith("/api/history/"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
            return
        try:
            game_id = int(path.rsplit("/", 1)[-1])
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid game ID."})
            return
        if not self.server.db.delete_game(game_id):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Game {game_id} not found."})
            return
        self._send_json(HTTPStatus.OK, {"deleted": True, "id": game_id})

    def do_POST(self) -> None:
        """Dispatch POST control and configuration endpoints."""
        path = urlparse(self.path).path
        routes = {
            "/api/new": self.server.controller.new_game,
            "/api/start": lambda _p: self.server.controller.start(),
            "/api/stop": lambda _p: self.server.controller.stop(),
            "/api/pause": lambda _p: self.server.controller.pause(),
            "/api/resume": lambda _p: self.server.controller.resume(),
            "/api/step": lambda p: self.server.controller.step(p.get("direction")),
            "/api/restart": lambda _p: self.server.controller.restart(),
            "/api/reset": lambda _p: self.server.controller.reset(),
            "/api/config": self.server.controller.update_config,
            "/api/place": self.server.controller.place,
            "/api/presets": self._handle_save_preset,
            "/api/presets/load": self._handle_load_preset,
            "/api/presets/delete": self._handle_delete_preset,
            "/api/race": self._handle_race,
            "/api/benchmark": run_benchmark,
            "/api/lab/run": lambda p: self.server.controller.run_lab_search(
                str(p.get("algorithm", "astar")), p.get("heuristic")
            ),
            "/api/duel/new": self.server.duel.new_duel,
            "/api/duel/steer": lambda p: self.server.duel.steer_human(str(p["direction"])),
            "/api/duel/tick": lambda _p: self.server.duel.tick(),
            "/api/history/delete": self._handle_delete_game,
        }
        handler = routes.get(path)
        if handler is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})
            return
        payload, err = self._read_json_body()
        if err is not None:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": err})
            return
        try:
            result = handler(payload)
            self._send_json(HTTPStatus.OK, result)
        except (ValueError, KeyError, TypeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    def _handle_save_preset(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Save current board and rules as a named SQLite preset."""
        name = str(payload.get("name", ""))
        cfg = self.server.controller.export_preset_config()
        preset = self.server.db.save_preset(name, cfg)
        return {"preset": preset, "presets": self.server.db.list_presets()}

    def _handle_load_preset(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Load a saved SQLite preset into the active game controller."""
        preset_id = int(payload["id"])
        preset = self.server.db.get_preset(preset_id)
        if preset is None:
            raise ValueError(f"Preset {preset_id} not found.")
        return self.server.controller.new_game(preset["config"])

    def _handle_delete_preset(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Delete a saved preset by ID."""
        preset_id = int(payload["id"])
        deleted = self.server.db.delete_preset(preset_id)
        if not deleted:
            raise ValueError(f"Preset {preset_id} not found.")
        return {"deleted": True, "presets": self.server.db.list_presets()}

    def _handle_race(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Run algorithm race and unlock 'A* Beats BFS' achievement when earned."""
        res = run_race(payload)
        by_algo = {r["algorithm"]: r for r in res.get("results", [])}
        astar_r, bfs_r = by_algo.get("astar"), by_algo.get("bfs")
        if astar_r and bfs_r:
            beats = astar_r["score"] > bfs_r["score"] or (
                astar_r["score"] >= bfs_r["score"]
                and astar_r["nodes_explored"] < bfs_r["nodes_explored"]
            )
            if beats:
                self.server.db.unlock_achievement("A* Beats BFS")
        res["achievements"] = self.server.db.list_achievements()
        return res

    def _handle_delete_game(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Delete a stored game and its cascaded runs/events."""
        game_id = int(payload["id"])
        if not self.server.db.delete_game(game_id):
            raise ValueError(f"Game {game_id} not found.")
        return {"deleted": True, "id": game_id}

    def _handle_replay(self, path: str) -> None:
        """Return stored game metadata, initial board, and replay frames."""
        try:
            game_id = int(path.rsplit("/", 1)[-1])
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid game ID."})
            return
        game = self.server.db.get_game_details(game_id)
        if game is None:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Game {game_id} not found."})
            return
        self._send_json(HTTPStatus.OK, build_replay_payload(game))

    def _send_text(
        self,
        status: HTTPStatus,
        text: str,
        content_type: str,
        *,
        disposition: str | None = None,
    ) -> None:
        """Send a UTF-8 text, CSV, or HTML response."""
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if disposition:
            self.send_header("Content-Disposition", disposition)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle_history(self, query: dict[str, list[str]]) -> None:
        """Serve paginated, filtered SQLite history records."""
        try:
            limit = int(query.get("limit", ["20"])[0])
            offset = int(query.get("offset", ["0"])[0])
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "limit and offset must be integers."})
            return
        data = self.server.db.get_history(
            limit=limit,
            offset=offset,
            algorithm=query.get("algorithm", [None])[0],
            mode=query.get("mode", [None])[0],
            result=query.get("result", [None])[0],
            search=query.get("search", [None])[0],
            sort=query.get("sort", ["id"])[0] or "id",
            order=query.get("order", ["DESC"])[0] or "DESC",
        )
        self._send_json(HTTPStatus.OK, data)

    def _handle_stream(self) -> None:
        """Stream live state updates over Server-Sent Events until disconnect."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            version, initial = self.server.controller.snapshot_with_version()
            self._write_sse_data(initial)
            while True:
                version, snapshot = self.server.controller.wait_for_update(version, timeout=1.0)
                if snapshot is None:
                    if self.server.controller.is_shutdown():
                        break
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
                else:
                    self._write_sse_data(snapshot)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return

    def _write_sse_data(self, payload: dict[str, Any]) -> None:
        """Write one SSE data frame and flush immediately."""
        encoded = f"data: {json.dumps(payload)}\n\n".encode("utf-8")
        self.wfile.write(encoded)
        self.wfile.flush()

    def _read_json_body(self) -> tuple[dict[str, Any], str | None]:
        """Parse an optional JSON object body with size validation."""
        raw_len = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_len)
        except ValueError:
            return {}, "Invalid Content-Length header."
        if length < 0 or length > MAX_BODY_BYTES:
            return {}, "Request body too large or invalid."
        if length == 0:
            return {}, None
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}, "Malformed JSON payload."
        if not isinstance(data, dict):
            return {}, "JSON body must be an object."
        return data, None

    def _serve_static(self, req_path: str) -> None:
        """Serve static files safely from web_dir, rejecting path traversal."""
        rel = "index.html" if req_path in ("", "/") else req_path.lstrip("/")
        candidate = os.path.realpath(os.path.join(self.server.web_dir, rel))
        web_root = self.server.web_dir
        if not (candidate == web_root or candidate.startswith(web_root + os.sep)):
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Access denied."})
            return
        if not os.path.isfile(candidate):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "File not found."})
            return
        mime, _ = mimetypes.guess_type(candidate)
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type == "application/javascript":
            content_type += "; charset=utf-8"
        with open(candidate, "rb") as fh:
            body = fh.read()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        """Serialize payload as UTF-8 JSON with Content-Length."""
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    *,
    db_path: str = DEFAULT_DB_PATH,
    web_dir: str = "web",
    quiet: bool = False,
) -> tuple[SnakeMindHTTPServer, SimulationController, Database]:
    """Create and wire Database, SimulationController, and SnakeMindHTTPServer."""
    db = Database(db_path=db_path)
    controller = SimulationController(db=db)
    server = SnakeMindHTTPServer(
        (host, port),
        SnakeMindHandler,
        controller=controller,
        db=db,
        web_dir=web_dir,
        quiet=quiet,
    )
    return server, controller, db
