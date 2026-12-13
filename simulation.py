"""Thread-safe simulation controller managing one loop per game via Lock and Event."""

import threading
import time
from typing import Any

from algorithms import ALGORITHMS, HEURISTICS, SearchResult, run_algorithm
from algorithms.safety import SafetyResult, direction_to_point, safe_search
from engine.game import GameEngine
from engine.state import DIRECTIONS, GameConfig, Point
from storage.db import Database


def _compute_depth(
    node: Point,
    parent_map: dict[Point, Point | None],
    memo: dict[Point, float],
) -> float:
    """Compute step depth from start using parent_map without recursion."""
    trail: list[Point] = []
    cur: Point | None = node
    while cur is not None and cur not in memo:
        trail.append(cur)
        cur = parent_map.get(cur)
    depth = memo[cur] if cur is not None else -1.0
    for pt in reversed(trail):
        depth += 1.0
        memo[pt] = depth
    return memo.get(node, 0.0)


def _build_node_info(res: SearchResult) -> dict[str, dict[str, Any]]:
    """Build per-node g, h, f, parent, and expansion order keyed by 'x,y'."""
    order_map = {pt: idx + 1 for idx, pt in enumerate(res.explored_order)}
    nodes: set[Point] = (
        set(res.explored_order) | set(res.parent_map.keys()) | set(res.costs.keys())
    )
    for snap in res.frontier_snapshots:
        nodes.update(snap)
    depth_memo: dict[Point, float] = {}
    info: dict[str, dict[str, Any]] = {}
    for pt in nodes:
        cost_entry = res.costs.get(pt)
        if cost_entry is not None:
            g_val: float | None = round(float(cost_entry["g"]), 3)
            h_val: float | None = (
                round(float(cost_entry["h"]), 3)
                if res.algorithm in ("greedy", "astar")
                else (0.0 if res.algorithm == "ucs" else None)
            )
            f_val: float | None = (
                round(float(cost_entry["f"]), 3)
                if res.algorithm in ("ucs", "greedy", "astar")
                else None
            )
        else:
            g_val = (
                _compute_depth(pt, res.parent_map, depth_memo)
                if pt in res.parent_map
                else None
            )
            h_val = None
            f_val = None
        parent = res.parent_map.get(pt)
        info[f"{pt[0]},{pt[1]}"] = {
            "g": g_val,
            "h": h_val,
            "f": f_val,
            "parent": list(parent) if parent is not None else None,
            "order": order_map.get(pt),
        }
    return info


def _serialize_search(res: SearchResult | None) -> dict[str, Any] | None:
    """Convert SearchResult to a JSON-safe summary with per-node search metadata."""
    if res is None:
        return None
    return {
        "algorithm": res.algorithm,
        "path": [list(p) for p in res.path],
        "explored_order": [list(p) for p in res.explored_order],
        "frontier_snapshots": [[list(p) for p in snap] for snap in res.frontier_snapshots],
        "nodes_explored": res.nodes_explored,
        "path_cost": res.path_cost,
        "time_ms": round(res.time_ms, 4),
        "success": res.success,
        "goal": list(res.goal) if res.goal is not None else None,
        "node_info": _build_node_info(res),
    }


def _serialize_safety(res: SafetyResult | None) -> dict[str, Any] | None:
    """Convert SafetyResult to JSON with separated path, food, and survival flags."""
    if res is None:
        return None
    return {
        "pathfinding_success": res.pathfinding_success,
        "food_collected": res.food_collected,
        "survival_success": res.survival_success,
        "raw_path_found": res.raw_path_found,
        "path_accepted": res.path_accepted,
        "strategy": res.strategy,
        "next_move": list(res.next_move) if res.next_move is not None else None,
        "chosen_path": [list(p) for p in res.chosen_path],
        "reachable_area": res.reachable_area,
        "time_ms": round(res.time_ms, 4),
    }


class SimulationController:
    """Coordinates one simulation thread, game state, AI planning, and SQLite saving."""

    def __init__(self, db: Database | None = None) -> None:
        """Initialize default game engine and thread synchronization primitives."""
        self._db = db
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._shutdown_event = threading.Event()
        self._stream_cond = threading.Condition()
        self._state_version = 0
        self._thread: threading.Thread | None = None
        self._loop_id = 0
        self._running = False
        self._paused = False
        self.mode = "ai"
        self.algorithm = "astar"
        self.heuristic = "manhattan"
        self.safety_enabled = True
        self.speed_ms = 120
        self.engine = GameEngine(GameConfig())
        self._move_log: list[dict[str, Any]] = []
        self._run_logs: list[dict[str, Any]] = []
        self._last_search: dict[str, Any] | None = None
        self._last_safety: dict[str, Any] | None = None
        self._saved_game_id: int | None = None
        self._started_at: float | None = None

    @property
    def is_running(self) -> bool:
        """Return True if a simulation thread is currently active."""
        with self._lock:
            return self._running

    @property
    def is_paused(self) -> bool:
        """Return True if the active simulation is paused."""
        with self._lock:
            return self._paused

    @property
    def active_thread(self) -> threading.Thread | None:
        """Return the active worker thread reference if alive."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return self._thread
            return None

    def _notify_listeners(self) -> None:
        """Bump state version and wake all SSE stream listeners."""
        with self._stream_cond:
            self._state_version += 1
            self._stream_cond.notify_all()

    def wait_for_update(
        self, last_version: int, timeout: float = 1.0
    ) -> tuple[int, dict[str, Any] | None]:
        """Wait until state version advances or timeout/shutdown occurs."""
        with self._stream_cond:
            if self._state_version == last_version and not self._shutdown_event.is_set():
                self._stream_cond.wait(timeout=timeout)
            if self._shutdown_event.is_set():
                return self._state_version, None
            changed = self._state_version != last_version
            version = self._state_version
        return version, self.snapshot() if changed else None

    def shutdown(self) -> None:
        """Stop simulation and wake SSE streams cleanly on server exit."""
        self._shutdown_event.set()
        self.stop()
        self._notify_listeners()

    def is_shutdown(self) -> bool:
        """Return True once shutdown() has been invoked."""
        return self._shutdown_event.is_set()

    def snapshot_with_version(self) -> tuple[int, dict[str, Any]]:
        """Return current stream version paired with a state snapshot."""
        with self._stream_cond:
            version = self._state_version
        return version, self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        """Return a thread-safe JSON-serializable snapshot of engine and status."""
        with self._lock:
            achievements = self._db.list_achievements() if self._db is not None else []
            return {
                "running": self._running,
                "paused": self._paused,
                "mode": self.mode,
                "algorithm": self.algorithm,
                "heuristic": self.heuristic,
                "safety_enabled": self.safety_enabled,
                "speed_ms": self.speed_ms,
                "saved_game_id": self._saved_game_id,
                "config": self.engine.config.to_dict(),
                "state": self.engine.state.to_dict(),
                "last_search": self._last_search,
                "last_safety": self._last_safety,
                "achievements": achievements,
            }

    def run_lab_search(
        self, algorithm: str, heuristic: str | None = None
    ) -> dict[str, Any]:
        """Execute a single search on the current board without mutating game state."""
        algo = str(algorithm).lower()
        if algo not in ALGORITHMS:
            raise ValueError(f"Unknown algorithm {algorithm!r}.")
        heur = str(heuristic or self.heuristic).lower()
        if heur not in HEURISTICS:
            raise ValueError(f"Unknown heuristic {heur!r}.")
        with self._lock:
            res = run_algorithm(
                algo,
                self.engine.state,
                self.engine.config,
                heuristic=heur,
                seed=self.engine.seed,
            )
            return {
                "state": self.engine.state.to_dict(),
                "config": self.engine.config.to_dict(),
                "search": _serialize_search(res),
            }

    def new_game(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Stop any active loop and create a new game from payload options."""
        self.stop()
        with self._lock:
            self._apply_session_options(payload)
            cfg_fields = self._extract_config_fields(payload, GameConfig().to_dict())
            cfg = GameConfig(**cfg_fields)
            snake = self._parse_points(payload.get("snake"))
            food = self._parse_points(payload.get("food"))
            obstacles = self._parse_points(payload.get("obstacles"))
            self.engine = GameEngine(cfg, snake=snake, food=food, obstacles=obstacles)
            self._reset_tracking()
        self._notify_listeners()
        return self.snapshot()

    def update_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Update speed, algorithm, or rule settings (live when non-structural)."""
        structural_keys = {
            "width", "height", "initial_length", "obstacle_density", "obstacle_count", "seed"
        }
        current = self.engine.config.to_dict()
        needs_rebuild = any(
            k in payload and payload[k] != current.get(k) for k in structural_keys
        )
        if needs_rebuild:
            return self.new_game({**current, **payload})
        with self._lock:
            self._apply_session_options(payload)
            updated = self._extract_config_fields(payload, current)
            self.engine.config = GameConfig(**updated)
            self._wake_event.set()
        self._notify_listeners()
        return self.snapshot()

    def _apply_session_options(self, payload: dict[str, Any]) -> None:
        """Validate and apply controller-level options (mode, algorithm, speed)."""
        if "mode" in payload:
            mode = str(payload["mode"]).lower()
            if mode not in ("ai", "manual"):
                raise ValueError("mode must be 'ai' or 'manual'.")
            self.mode = mode
        if "algorithm" in payload:
            algo = str(payload["algorithm"]).lower()
            if algo not in ALGORITHMS:
                raise ValueError(f"Unknown algorithm {algo!r}.")
            self.algorithm = algo
        if "heuristic" in payload:
            heur = str(payload["heuristic"]).lower()
            if heur not in HEURISTICS:
                raise ValueError(f"Unknown heuristic {heur!r}.")
            self.heuristic = heur
        if "safety_enabled" in payload:
            self.safety_enabled = bool(payload["safety_enabled"])
        if "speed_ms" in payload:
            speed = int(payload["speed_ms"])
            if not 10 <= speed <= 2000:
                raise ValueError("speed_ms must be between 10 and 2000.")
            self.speed_ms = speed

    def _extract_config_fields(
        self, payload: dict[str, Any], base: dict[str, Any]
    ) -> dict[str, Any]:
        """Merge allowed GameConfig fields from payload onto base."""
        fields = dict(base)
        int_keys = (
            "width", "height", "initial_length", "food_count", "score_per_food"
        )
        for key in int_keys:
            if key in payload and payload[key] is not None:
                fields[key] = int(payload[key])
        for opt_int in ("obstacle_count", "max_steps", "seed"):
            if opt_int in payload:
                val = payload[opt_int]
                fields[opt_int] = int(val) if val is not None else None
        if "obstacle_density" in payload and payload["obstacle_density"] is not None:
            fields["obstacle_density"] = float(payload["obstacle_density"])
        if "direction" in payload and payload["direction"] is not None:
            fields["direction"] = str(payload["direction"]).upper()
        bool_keys = ("respawn_food", "wall_collision", "obstacle_collision", "self_collision")
        for key in bool_keys:
            if key in payload:
                fields[key] = bool(payload[key])
        return fields

    def _parse_points(self, raw: Any) -> list[Point] | None:
        """Convert JSON coordinate arrays [[x, y], ...] into list[Point] or None."""
        if raw is None:
            return None
        if not isinstance(raw, list):
            raise ValueError("Coordinates must be a list of [x, y] pairs.")
        return [(int(pt[0]), int(pt[1])) for pt in raw]

    def _reset_tracking(self) -> None:
        """Clear per-game logs, search caches, and DB save ID."""
        self._move_log.clear()
        self._run_logs.clear()
        self._last_search = None
        self._last_safety = None
        self._saved_game_id = None
        self._started_at = None

    def start(self) -> dict[str, Any]:
        """Start one simulation thread guarded by Lock and Event."""
        with self._lock:
            if self._running and self._thread is not None and self._thread.is_alive():
                if self._paused:
                    self._paused = False
                    self._wake_event.set()
                    self._notify_listeners()
                return self.snapshot()
            if self.engine.state.game_over:
                return self.snapshot()
            self._loop_id += 1
            my_id = self._loop_id
            self._stop_event.clear()
            self._wake_event.clear()
            self._running = True
            self._paused = False
            if self._started_at is None:
                self._started_at = time.perf_counter()
            self._thread = threading.Thread(
                target=self._run_loop, args=(my_id,), daemon=True, name=f"sim-{my_id}"
            )
            self._thread.start()
        self._notify_listeners()
        return self.snapshot()

    def pause(self) -> dict[str, Any]:
        """Pause simulation while preserving exact state."""
        with self._lock:
            if self._running and not self._paused:
                self._paused = True
                self._wake_event.set()
        self._notify_listeners()
        return self.snapshot()

    def resume(self) -> dict[str, Any]:
        """Resume a paused simulation from its exact state."""
        with self._lock:
            if self._running and self._paused:
                self._paused = False
                self._wake_event.set()
        self._notify_listeners()
        return self.snapshot()

    def stop(self) -> dict[str, Any]:
        """Terminate any active simulation thread safely and immediately."""
        with self._lock:
            self._stop_event.set()
            self._wake_event.set()
            self._loop_id += 1
            thread = self._thread
            self._running = False
            self._paused = False
            self._thread = None
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=1.5)
        self._notify_listeners()
        return self.snapshot()

    def restart(self) -> dict[str, Any]:
        """Stop active loop and restore initial config and seed."""
        self.stop()
        with self._lock:
            self.engine.restart()
            self._reset_tracking()
        self._notify_listeners()
        return self.snapshot()

    def reset(self) -> dict[str, Any]:
        """Stop active loop and restore factory default settings."""
        return self.new_game(
            {"mode": "ai", "algorithm": "astar", "heuristic": "manhattan", "safety_enabled": True, "speed_ms": 120}
        )

    def step(self, direction: str | None = None) -> dict[str, Any]:
        """Advance exactly one logical move (auto-pausing if loop is active)."""
        with self._lock:
            if direction is not None:
                direction = str(direction).upper()
                if direction not in DIRECTIONS:
                    raise ValueError(f"Invalid direction: {direction!r}.")
            if self._running and not self._paused:
                self._paused = True
                self._wake_event.set()
            self._step_locked(direction=direction)
        self._notify_listeners()
        return self.snapshot()

    def place(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Place, move, rotate, clear, or erase board items with Stage 1 validation."""
        kind = str(payload.get("type") or payload.get("kind") or "").lower()
        if kind == "direction":
            with self._lock:
                self.engine.set_direction(str(payload["direction"]).upper())
            self._notify_listeners()
            return self.snapshot()
        if self._running:
            self.stop()
        with self._lock:
            self._apply_editor_action(kind, payload)
        self._notify_listeners()
        return self.snapshot()

    def _apply_editor_action(self, kind: str, payload: dict[str, Any]) -> None:
        """Execute a validated board mutation while simulation is stopped."""
        if kind == "rotate_head":
            self._rotate_head_locked()
        elif kind == "clear":
            self._clear_board_locked()
        elif kind == "move_food":
            src = (int(payload["from_x"]), int(payload["from_y"]))
            dst = (int(payload["to_x"]), int(payload["to_y"]))
            if src not in self.engine.state.food:
                raise ValueError(f"No food at {src} to move.")
            if src != dst:
                self.engine.validate_food_placement(dst)
                self.engine.remove_food(src)
                self.engine.place_food(dst)
        elif kind == "move_snake":
            dst = (int(payload["to_x"]), int(payload["to_y"]))
            self.engine.validate_snake_placement([dst])
            self.engine.place_snake([dst])
        elif kind == "snake" and "snake" in payload:
            pts = self._parse_points(payload["snake"]) or []
            direction = str(payload["direction"]).upper() if payload.get("direction") else None
            self.engine.place_snake(pts, direction=direction)
        else:
            pt = (int(payload["x"]), int(payload["y"]))
            self._apply_cell_place(kind, pt, payload)

    def _rotate_head_locked(self) -> None:
        """Cycle head direction clockwise (UP->RIGHT->DOWN->LEFT), avoiding neck."""
        order = ("UP", "RIGHT", "DOWN", "LEFT")
        state = self.engine.state
        idx = order.index(state.direction) if state.direction in order else 0
        has_neck = len(state.snake) > 1 and self.engine.config.self_collision
        for offset in range(1, 5):
            cand = order[(idx + offset) % 4]
            dx, dy = DIRECTIONS[cand]
            nxt = (state.head[0] + dx, state.head[1] + dy)
            if has_neck and nxt == state.snake[1]:
                continue
            state.direction = cand
            return

    def _clear_board_locked(self) -> None:
        """Remove all walls and food and reset progress counters cleanly."""
        state = self.engine.state
        state.obstacles.clear()
        state.food.clear()
        state.score = 0
        state.food_collected = 0
        state.steps = 0
        state.pending_growth = 0
        state.game_over = False
        state.won = False
        state.termination_reason = None
        self._reset_tracking()

    def export_preset_config(self) -> dict[str, Any]:
        """Return full board and rule configuration suitable for saving as a preset."""
        with self._lock:
            state = self.engine.state
            return {
                **self.engine.config.to_dict(),
                "mode": self.mode,
                "algorithm": self.algorithm,
                "heuristic": self.heuristic,
                "safety_enabled": self.safety_enabled,
                "speed_ms": self.speed_ms,
                "snake": [list(pt) for pt in state.snake],
                "food": [list(pt) for pt in state.food],
                "obstacles": [list(pt) for pt in sorted(state.obstacles)],
            }

    def _apply_cell_place(
        self, kind: str, pt: Point, payload: dict[str, Any]
    ) -> None:
        """Apply single-cell placement or erasure to GameEngine."""
        if kind == "food":
            self.engine.place_food(pt)
        elif kind in ("obstacle", "wall"):
            self.engine.place_obstacle(pt)
        elif kind == "snake":
            direction = str(payload["direction"]).upper() if payload.get("direction") else None
            self.engine.place_snake([pt], direction=direction)
        elif kind == "erase":
            self.engine.remove_food(pt)
            self.engine.remove_obstacle(pt)
        else:
            raise ValueError(f"Unsupported placement type: {kind!r}.")

    def _run_loop(self, my_id: int) -> None:
        """Background worker executing one step per interval until stopped/finished."""
        while not self._stop_event.is_set():
            with self._lock:
                if my_id != self._loop_id or not self._running:
                    return
                if self.engine.state.game_over:
                    self._running = False
                    self._thread = None
                    break
                paused = self._paused
                delay = max(0.01, self.speed_ms / 1000.0)
            if paused:
                self._wake_event.wait(timeout=0.1)
                self._wake_event.clear()
                continue
            self._execute_loop_tick(my_id)
            self._wake_event.wait(timeout=delay)
            self._wake_event.clear()
        self._notify_listeners()

    def _execute_loop_tick(self, my_id: int) -> None:
        """Run one locked tick if this loop generation is still active and unpaused."""
        with self._lock:
            if (
                my_id != self._loop_id
                or not self._running
                or self._paused
                or self._stop_event.is_set()
                or self.engine.state.game_over
            ):
                return
            self._step_locked()
            if self.engine.state.game_over:
                self._running = False
                self._thread = None
        self._notify_listeners()

    def _step_locked(self, direction: str | None = None) -> None:
        """Advance engine one tick under _lock and persist to SQLite if game ends."""
        if self.engine.state.game_over:
            return
        if self._started_at is None:
            self._started_at = time.perf_counter()
        move_dir = direction if direction is not None else self._plan_ai_direction()
        res = self.engine.step(move_dir)
        event_type = (
            "win"
            if res.won
            else (res.termination_reason or ("eat" if res.ate_food else "move"))
        )
        self._move_log.append(
            {"step": res.steps, "move": self.engine.state.direction, "event_type": event_type}
        )
        if res.game_over and self._saved_game_id is None and self._db is not None:
            duration_ms = (time.perf_counter() - self._started_at) * 1000.0
            self._saved_game_id = self._db.save_game(
                mode=self.mode,
                algorithm=self.algorithm,
                seed=self.engine.seed,
                config=self.engine.config.to_dict(),
                score=res.score,
                food_collected=res.food_collected,
                steps=res.steps,
                result=res.termination_reason or "finished",
                duration_ms=duration_ms,
                runs=self._run_logs,
                events=self._move_log,
            )
            if res.won:
                self._db.unlock_achievement("First Win")
            if res.food_collected >= 50 or self._db.get_total_food_collected() >= 50:
                self._db.unlock_achievement("50 Food")

    def _plan_ai_direction(self) -> str | None:
        """Compute next direction using AI planner (with or without safety check)."""
        if self.mode != "ai":
            return None
        state, cfg = self.engine.state, self.engine.config
        if self.safety_enabled:
            s_res = safe_search(
                self.algorithm, state, cfg, heuristic=self.heuristic, seed=self.engine.seed
            )
            self._last_safety = _serialize_safety(s_res)
            self._last_search = _serialize_search(s_res.search_result)
            self._record_run(s_res.search_result, s_res.pathfinding_success)
            nxt = s_res.next_move
        else:
            raw = run_algorithm(
                self.algorithm, state, cfg, heuristic=self.heuristic, seed=self.engine.seed
            )
            self._last_safety = None
            self._last_search = _serialize_search(raw)
            self._record_run(raw, raw.success)
            nxt = raw.path[0] if raw.success and raw.path else None
        if nxt is None:
            return None
        return direction_to_point(
            state.head, nxt, cfg.width, cfg.height, not cfg.wall_collision
        )

    def _record_run(self, res: SearchResult, success: bool) -> None:
        """Append one search run's metrics for SQLite persistence."""
        self._run_logs.append(
            {
                "algorithm": res.algorithm or self.algorithm,
                "nodes_explored": res.nodes_explored,
                "path_length": len(res.path),
                "path_cost": res.path_cost,
                "time_ms": res.time_ms,
                "success": success,
            }
        )
