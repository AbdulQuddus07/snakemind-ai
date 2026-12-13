"""Headless algorithm race, N-game benchmark, and AI vs Human duel logic."""

import random
import threading
import time
from typing import Any

from algorithms import ALGORITHMS, HEURISTICS, SearchResult, run_algorithm
from algorithms.safety import direction_to_point, safe_search
from engine.game import GameEngine
from engine.state import DIRECTIONS, GameConfig, Point

MAX_RACE_ALGORITHMS = 5
MAX_BENCHMARK_GAMES = 200
DEFAULT_HEADLESS_MAX_STEPS = 250


def _build_config(payload: dict[str, Any], seed: int) -> GameConfig:
    """Build a validated GameConfig from request payload using a shared seed."""
    raw_max = payload.get("max_steps")
    max_steps = int(raw_max) if raw_max is not None else DEFAULT_HEADLESS_MAX_STEPS
    return GameConfig(
        width=int(payload.get("width", 15)),
        height=int(payload.get("height", 15)),
        initial_length=int(payload.get("initial_length", 3)),
        direction=str(payload.get("direction", "RIGHT")).upper(),
        food_count=int(payload.get("food_count", 1)),
        respawn_food=bool(payload.get("respawn_food", True)),
        obstacle_density=float(payload.get("obstacle_density", 0.0)),
        obstacle_count=(
            int(payload["obstacle_count"])
            if payload.get("obstacle_count") is not None
            else None
        ),
        wall_collision=bool(payload.get("wall_collision", True)),
        obstacle_collision=bool(payload.get("obstacle_collision", True)),
        self_collision=bool(payload.get("self_collision", True)),
        max_steps=max_steps,
        score_per_food=int(payload.get("score_per_food", 10)),
        seed=seed,
    )


def _parse_points(raw: Any) -> list[Point] | None:
    """Parse optional JSON coordinate pairs into list[Point]."""
    if raw is None:
        return None
    if not isinstance(raw, list):
        raise ValueError("Board coordinates must be a list of [x, y] pairs.")
    return [(int(pt[0]), int(pt[1])) for pt in raw]


def _validate_algorithms(raw: Any, *, max_count: int | None = None) -> list[str]:
    """Validate and deduplicate requested algorithm names preserving order."""
    if not isinstance(raw, list) or not raw:
        raise ValueError("Select at least one algorithm.")
    algos: list[str] = []
    for item in raw:
        key = str(item).lower()
        if key not in ALGORITHMS:
            raise ValueError(f"Unknown algorithm: {item!r}.")
        if key not in algos:
            algos.append(key)
    if max_count is not None and len(algos) > max_count:
        raise ValueError(f"At most {max_count} algorithms allowed per race.")
    return algos


def _plan_step(
    algorithm: str,
    engine: GameEngine,
    *,
    heuristic: str,
    safety_enabled: bool,
    step_seed: int,
) -> tuple[str | None, SearchResult]:
    """Run one AI search (with optional safety check) and return (direction, SearchResult)."""
    state, cfg = engine.state, engine.config
    if safety_enabled:
        s_res = safe_search(
            algorithm,
            state,
            cfg,
            heuristic=heuristic,
            seed=step_seed,
            compute_area=False,
        )
        nxt = s_res.next_move
        search_res = s_res.search_result
    else:
        search_res = run_algorithm(
            algorithm, state, cfg, heuristic=heuristic, seed=step_seed
        )
        nxt = search_res.path[0] if search_res.success and search_res.path else None
    if nxt is None:
        return None, search_res
    move_dir = direction_to_point(
        state.head, nxt, cfg.width, cfg.height, not cfg.wall_collision
    )
    return move_dir, search_res


def _run_episode(
    algorithm: str,
    cfg: GameConfig,
    *,
    heuristic: str,
    safety_enabled: bool,
    snake: list[Point] | None = None,
    food: list[Point] | None = None,
    obstacles: list[Point] | None = None,
    record_moves: bool = False,
) -> dict[str, Any]:
    """Run one headless game episode and collect real performance metrics."""
    engine = GameEngine(cfg, snake=snake, food=food, obstacles=obstacles)
    t0 = time.perf_counter()
    nodes_total = 0
    path_len_sum = 0
    path_cost_sum = 0.0
    search_count = 0
    search_time_ms = 0.0
    move_log: list[dict[str, Any]] = []
    max_turns = cfg.max_steps or DEFAULT_HEADLESS_MAX_STEPS

    for step_idx in range(max_turns):
        if engine.state.game_over:
            break
        move_dir, s_res = _plan_step(
            algorithm,
            engine,
            heuristic=heuristic,
            safety_enabled=safety_enabled,
            step_seed=(cfg.seed or 0) + step_idx,
        )
        nodes_total += s_res.nodes_explored
        search_time_ms += s_res.time_ms
        if s_res.success:
            search_count += 1
            path_len_sum += len(s_res.path)
            path_cost_sum += s_res.path_cost
        step_res = engine.step(move_dir)
        if record_moves:
            event_type = (
                "win"
                if step_res.won
                else (step_res.termination_reason or ("eat" if step_res.ate_food else "move"))
            )
            move_log.append(
                {
                    "step": step_res.steps,
                    "move": engine.state.direction,
                    "event_type": event_type,
                    "score": step_res.score,
                    "food_collected": step_res.food_collected,
                    "food": [list(f) for f in engine.state.food],
                    "nodes_explored": s_res.nodes_explored,
                }
            )

    total_ms = (time.perf_counter() - t0) * 1000.0
    st = engine.state
    survived = (
        not st.game_over or st.won or st.termination_reason == "max_steps"
    )
    collisions = (
        1
        if st.termination_reason in ("wall_collision", "obstacle_collision", "self_collision")
        else 0
    )
    avg_len = (path_len_sum / search_count) if search_count else 0.0
    avg_cost = (path_cost_sum / search_count) if search_count else 0.0
    result = {
        "algorithm": algorithm,
        "score": st.score,
        "food_collected": st.food_collected,
        "steps": st.steps,
        "survival": survived,
        "collisions": collisions,
        "termination_reason": st.termination_reason,
        "nodes_explored": nodes_total,
        "path_length": round(avg_len, 2),
        "path_cost": round(avg_cost, 2),
        "time_ms": round(search_time_ms, 3),
        "total_time_ms": round(total_ms, 3),
    }
    if record_moves:
        result["move_log"] = move_log
    return result


def run_race(payload: dict[str, Any]) -> dict[str, Any]:
    """Run up to 5 algorithms headlessly on identical copies of one seeded board."""
    algos = _validate_algorithms(payload.get("algorithms"), max_count=MAX_RACE_ALGORITHMS)
    heuristic = str(payload.get("heuristic", "manhattan")).lower()
    if heuristic not in HEURISTICS:
        raise ValueError(f"Unknown heuristic: {heuristic!r}.")
    safety_enabled = bool(payload.get("safety_enabled", True))
    raw_seed = payload.get("seed")
    seed = (
        int(raw_seed)
        if raw_seed is not None
        else random.SystemRandom().randint(1, 2**31 - 1)
    )
    cfg = _build_config(payload, seed)
    snake = _parse_points(payload.get("snake"))
    food = _parse_points(payload.get("food"))
    obstacles = _parse_points(payload.get("obstacles"))

    template = GameEngine(cfg, snake=snake, food=food, obstacles=obstacles)
    initial_board = template.state.to_dict()

    results = [
        _run_episode(
            algo,
            cfg,
            heuristic=heuristic,
            safety_enabled=safety_enabled,
            snake=snake,
            food=food,
            obstacles=obstacles,
            record_moves=True,
        )
        for algo in algos
    ]
    ranked = sorted(
        results,
        key=lambda r: (
            r["score"],
            r["food_collected"],
            1 if r["survival"] else 0,
            -r["time_ms"],
        ),
        reverse=True,
    )
    return {
        "seed": seed,
        "config": cfg.to_dict(),
        "initial_board": initial_board,
        "results": results,
        "winner": ranked[0]["algorithm"] if ranked else None,
    }


def run_benchmark(payload: dict[str, Any]) -> dict[str, Any]:
    """Run N seeded games (seed+0 .. seed+N-1) per algorithm and average real metrics."""
    algos = _validate_algorithms(payload.get("algorithms"))
    n_games = int(payload.get("n", 50))
    if not 1 <= n_games <= MAX_BENCHMARK_GAMES:
        raise ValueError(f"n must be between 1 and {MAX_BENCHMARK_GAMES}.")
    heuristic = str(payload.get("heuristic", "manhattan")).lower()
    if heuristic not in HEURISTICS:
        raise ValueError(f"Unknown heuristic: {heuristic!r}.")
    safety_enabled = bool(payload.get("safety_enabled", True))
    raw_seed = payload.get("seed")
    base_seed = int(raw_seed) if raw_seed is not None else 1000

    summaries: list[dict[str, Any]] = []
    for algo in algos:
        runs = [
            _run_episode(
                algo,
                _build_config(payload, base_seed + idx),
                heuristic=heuristic,
                safety_enabled=safety_enabled,
                record_moves=False,
            )
            for idx in range(n_games)
        ]
        summaries.append(_summarize_benchmark(algo, n_games, runs))

    return {
        "base_seed": base_seed,
        "n": n_games,
        "config": _build_config(payload, base_seed).to_dict(),
        "results": summaries,
    }


def _summarize_benchmark(
    algorithm: str, n_games: int, runs: list[dict[str, Any]]
) -> dict[str, Any]:
    """Compute averaged real metrics from N completed episodes."""
    return {
        "algorithm": algorithm,
        "games": n_games,
        "avg_score": round(sum(r["score"] for r in runs) / n_games, 2),
        "avg_food": round(sum(r["food_collected"] for r in runs) / n_games, 2),
        "avg_steps": round(sum(r["steps"] for r in runs) / n_games, 2),
        "survival_rate": round(100.0 * sum(1 for r in runs if r["survival"]) / n_games, 1),
        "collision_rate": round(100.0 * sum(r["collisions"] for r in runs) / n_games, 1),
        "avg_nodes_explored": round(sum(r["nodes_explored"] for r in runs) / n_games, 2),
        "avg_path_length": round(sum(r["path_length"] for r in runs) / n_games, 2),
        "avg_path_cost": round(sum(r["path_cost"] for r in runs) / n_games, 2),
        "avg_time_ms": round(sum(r["time_ms"] for r in runs) / n_games, 3),
        "total_time_ms": round(sum(r["total_time_ms"] for r in runs), 2),
    }


class DuelSession:
    """Manages an AI vs Human split-screen duel on identical seeded boards."""

    def __init__(self) -> None:
        """Initialize a default duel session with thread lock."""
        self._lock = threading.Lock()
        self.algorithm = "astar"
        self.heuristic = "manhattan"
        self.safety_enabled = True
        self.speed_ms = 160
        self.seed = 42
        self.human = GameEngine(GameConfig(width=15, height=15, seed=self.seed))
        self.ai = GameEngine(GameConfig(width=15, height=15, seed=self.seed))
        self._ai_nodes = 0

    def new_duel(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Reset human and AI engines onto identical fresh seeded boards."""
        algo = str(payload.get("algorithm", self.algorithm)).lower()
        if algo not in ALGORITHMS:
            raise ValueError(f"Unknown algorithm: {algo!r}.")
        raw_seed = payload.get("seed")
        seed = (
            int(raw_seed)
            if raw_seed is not None
            else random.SystemRandom().randint(1, 2**31 - 1)
        )
        cfg = _build_config(payload, seed)
        speed = int(payload.get("speed_ms", self.speed_ms))
        if not 40 <= speed <= 1000:
            raise ValueError("speed_ms must be between 40 and 1000.")
        with self._lock:
            self.algorithm = algo
            self.safety_enabled = bool(payload.get("safety_enabled", True))
            self.speed_ms = speed
            self.seed = seed
            self.human = GameEngine(cfg)
            self.ai = GameEngine(cfg)
            self._ai_nodes = 0
            return self._snapshot_locked()

    def steer_human(self, direction: str) -> dict[str, Any]:
        """Queue a legal direction change for the human snake."""
        clean = str(direction).upper()
        if clean not in DIRECTIONS:
            raise ValueError(f"Invalid direction: {direction!r}.")
        with self._lock:
            if not self.human.state.game_over:
                self.human.set_direction(clean)
            return self._snapshot_locked()

    def tick(self) -> dict[str, Any]:
        """Advance both human and active AI snakes by one synchronized tick."""
        with self._lock:
            if not self.human.state.game_over:
                self.human.step()
            if not self.ai.state.game_over:
                move_dir, s_res = _plan_step(
                    self.algorithm,
                    self.ai,
                    heuristic=self.heuristic,
                    safety_enabled=self.safety_enabled,
                    step_seed=self.seed + self.ai.state.steps,
                )
                self._ai_nodes += s_res.nodes_explored
                self.ai.step(move_dir)
            return self._snapshot_locked()

    def snapshot(self) -> dict[str, Any]:
        """Return thread-safe snapshot of both boards, scores, and winner."""
        with self._lock:
            return self._snapshot_locked()

    def _snapshot_locked(self) -> dict[str, Any]:
        """Build duel state payload while holding _lock."""
        h, a = self.human.state, self.ai.state
        finished = h.game_over and a.game_over
        winner: str | None = None
        if finished:
            if h.score > a.score:
                winner = "human"
            elif a.score > h.score:
                winner = "ai"
            elif h.food_collected > a.food_collected:
                winner = "human"
            elif a.food_collected > h.food_collected:
                winner = "ai"
            else:
                winner = "tie"
        return {
            "seed": self.seed,
            "algorithm": self.algorithm,
            "speed_ms": self.speed_ms,
            "finished": finished,
            "winner": winner,
            "ai_nodes": self._ai_nodes,
            "human": h.to_dict(),
            "ai": a.to_dict(),
        }
