"""Safety / survival brain: virtual simulation, flood fill, and fallback planning."""

import random
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable

from algorithms import bfs, run_algorithm
from algorithms.base import SearchResult, build_result, get_neighbors, is_wrapped
from engine.game import GameEngine
from engine.state import DIRECTIONS, GameConfig, GameState, Point


@dataclass
class SafetyResult:
    """Result from safety-checked planning with separate path, food, and survival flags."""

    pathfinding_success: bool
    food_collected: int
    survival_success: bool
    raw_path_found: bool
    path_accepted: bool
    strategy: str
    next_move: Point | None
    chosen_path: list[Point]
    search_result: SearchResult
    fallback_result: SearchResult | None = None
    reachable_area: int = 0
    time_ms: float = 0.0


@dataclass
class EpisodeReport:
    """Summary of running a safety-wrapped agent across a full game episode."""

    pathfinding_success: bool
    food_collected: int
    survival_success: bool
    steps: int
    score: int
    termination_reason: str | None
    safe_paths_accepted: int
    fallbacks_used: int


def direction_to_point(
    src: Point, dst: Point, width: int, height: int, wrap: bool
) -> str | None:
    """Return the cardinal direction stepping from src to dst, or None if non-adjacent."""
    for direction, (dx, dy) in DIRECTIONS.items():
        nx, ny = src[0] + dx, src[1] + dy
        if wrap:
            nx %= width
            ny %= height
        if (nx, ny) == dst:
            return direction
    return None


def _virtual_config(state: GameState, config: GameConfig | None) -> GameConfig:
    """Return a deterministic GameConfig for virtual path simulation."""
    if config is None:
        return GameConfig(width=state.width, height=state.height, food_count=0, seed=0)
    if config.seed is not None:
        return config
    data = config.to_dict()
    data["seed"] = 0
    return GameConfig(**data)


def _virtual_engine(state: GameState, config: GameConfig | None) -> GameEngine:
    """Create a lightweight GameEngine around a cloned state without board rebuild."""
    sim_cfg = _virtual_config(state, config)
    eng = GameEngine.__new__(GameEngine)
    eng.config = sim_cfg
    eng.seed = sim_cfg.seed or 0
    eng._initial_snake = None
    eng._initial_food = None
    eng._initial_obstacles = None
    eng._rng = random.Random(eng.seed)
    eng.state = state.clone()
    return eng


def simulate_path(
    state: GameState, path: list[Point], config: GameConfig | None = None
) -> tuple[GameState, bool]:
    """Simulate moving the snake along path on a cloned state without mutating state."""
    virtual_engine = _virtual_engine(state, config)
    sim_cfg = virtual_engine.config
    wrap = not sim_cfg.wall_collision
    for target in path:
        move_dir = direction_to_point(
            virtual_engine.state.head, target, sim_cfg.width, sim_cfg.height, wrap
        )
        if move_dir is None:
            return virtual_engine.state, False
        step_res = virtual_engine.step(move_dir)
        if virtual_engine.state.head != target or (step_res.game_over and not step_res.won):
            return virtual_engine.state, False
    return virtual_engine.state, True


def _blocked_for_flood(
    state: GameState, config: GameConfig | None, include_tail: bool
) -> set[Point]:
    """Return snake body cells considered impassable during flood fill."""
    if config is not None and not config.self_collision:
        return set()
    if include_tail and state.pending_growth == 0 and len(state.snake) > 1:
        return set(state.snake[:-1])
    return set(state.snake)


def _reachable_cells(
    state: GameState,
    start: Point,
    config: GameConfig | None = None,
    *,
    include_tail: bool = False,
) -> set[Point]:
    """Return the set of cells reachable from start via 4-neighbor BFS."""
    blocked = _blocked_for_flood(state, config, include_tail)
    check_obs = config is None or config.obstacle_collision
    if not state.in_bounds(start):
        return set()
    if start != state.head and (start in blocked or (check_obs and start in state.obstacles)):
        return set()
    visited: set[Point] = {start}
    queue: deque[Point] = deque([start])
    while queue:
        cur = queue.popleft()
        for _, nxt in get_neighbors(state, cur, config, blocked=blocked):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return visited


def flood_fill(
    state: GameState,
    start: Point | None = None,
    config: GameConfig | None = None,
    *,
    include_tail: bool = False,
) -> int:
    """Count reachable free cells from start (or from the snake's head if omitted)."""
    origin = state.head if start is None else start
    visited = _reachable_cells(state, origin, config, include_tail=include_tail)
    if start is None or start == state.head:
        visited.discard(state.head)
    return len(visited)


def can_reach_tail(state: GameState, config: GameConfig | None = None) -> bool:
    """Return True if the snake's head can reach its tail on the given state."""
    if len(state.snake) <= 1:
        return True
    include_tail = state.pending_growth == 0
    reachable = _reachable_cells(state, state.head, config, include_tail=include_tail)
    if include_tail:
        return state.tail in reachable
    wrap = is_wrapped(state, config)
    return any(
        direction_to_point(pt, state.tail, state.width, state.height, wrap) is not None
        for pt in reachable
        if pt != state.head
    )


def is_path_safe(
    state: GameState, path: list[Point], config: GameConfig | None = None
) -> bool:
    """Simulate path on a virtual copy and verify tail reachability afterwards."""
    if not path:
        return False
    sim_state, sim_ok = simulate_path(state, path, config)
    if not sim_ok:
        return False
    if sim_state.won:
        return True
    return can_reach_tail(sim_state, config)


def _best_area_neighbor(
    state: GameState, config: GameConfig | None
) -> tuple[Point | None, int, list[Point]]:
    """Evaluate legal neighbors after 1-step simulation and return max-area move."""
    neighbors = get_neighbors(state, state.head, config)
    best_move: Point | None = None
    best_area = -1
    frontier: list[Point] = []
    for _, nxt in neighbors:
        frontier.append(nxt)
        sim_state, sim_ok = simulate_path(state, [nxt], config)
        if not sim_ok:
            continue
        area = flood_fill(sim_state, config=config)
        if area > best_area:
            best_area = area
            best_move = nxt
    return best_move, max(best_area, 0), frontier


def fallback_move(
    state: GameState, config: GameConfig | None = None
) -> tuple[SearchResult, str, int]:
    """Choose tail-chase or largest-reachable-area move when no safe food path exists."""
    t0 = time.perf_counter()
    if len(state.snake) > 1 and state.pending_growth == 0:
        tail_res = bfs.search(state, config, goal=state.tail)
        if tail_res.success and tail_res.path:
            sim_state, sim_ok = simulate_path(state, [tail_res.path[0]], config)
            if sim_ok and (sim_state.won or can_reach_tail(sim_state, config)):
                area = flood_fill(sim_state, config=config)
                return tail_res, "tail_chase", area
    best_move, best_area, frontier = _best_area_neighbor(state, config)
    if best_move is not None:
        res = build_result(
            "largest_area",
            t0,
            path=[best_move],
            explored_order=[best_move],
            frontier_snapshots=[frontier],
            path_cost=1.0,
            success=True,
            goal=best_move,
            parent_map={state.head: None, best_move: state.head},
        )
        return res, "largest_area", best_area
    empty = build_result(
        "boxed_in", t0, path=[], explored_order=[], frontier_snapshots=[], path_cost=0.0, success=False
    )
    return empty, "boxed_in", 0


def _invoke_planner(
    algorithm: str | Callable[..., SearchResult],
    state: GameState,
    config: GameConfig | None,
    *,
    goal: Point | None,
    heuristic: str,
    seed: int | None,
) -> SearchResult:
    """Run either a named registered algorithm or a custom search callable."""
    if callable(algorithm):
        return algorithm(state, config, goal=goal)
    return run_algorithm(
        algorithm, state, config, goal=goal, heuristic=heuristic, seed=seed
    )


def safe_search(
    algorithm: str | Callable[..., SearchResult],
    state: GameState,
    config: GameConfig | None = None,
    *,
    goal: Point | None = None,
    heuristic: str = "manhattan",
    seed: int | None = None,
    compute_area: bool = True,
) -> SafetyResult:
    """Plan with any search algorithm, accepting only paths passing virtual tail check."""
    t0 = time.perf_counter()
    raw_res = _invoke_planner(
        algorithm, state, config, goal=goal, heuristic=heuristic, seed=seed
    )
    if raw_res.success and raw_res.path and is_path_safe(state, raw_res.path, config):
        area = 0
        if compute_area:
            sim_state, _ = simulate_path(state, [raw_res.path[0]], config)
            area = flood_fill(sim_state, config=config)
        eaten = 1 if raw_res.path[0] in state.food else 0
        return SafetyResult(
            pathfinding_success=True,
            food_collected=eaten,
            survival_success=True,
            raw_path_found=True,
            path_accepted=True,
            strategy="safe_path",
            next_move=raw_res.path[0],
            chosen_path=list(raw_res.path),
            search_result=raw_res,
            reachable_area=area,
            time_ms=(time.perf_counter() - t0) * 1000.0,
        )
    fb_res, strategy, area = fallback_move(state, config)
    next_pt = fb_res.path[0] if fb_res.path else None
    eaten = 1 if next_pt is not None and next_pt in state.food else 0
    return SafetyResult(
        pathfinding_success=False,
        food_collected=eaten,
        survival_success=strategy != "boxed_in",
        raw_path_found=raw_res.success,
        path_accepted=False,
        strategy=strategy,
        next_move=next_pt,
        chosen_path=list(fb_res.path),
        search_result=raw_res,
        fallback_result=fb_res,
        reachable_area=area,
        time_ms=(time.perf_counter() - t0) * 1000.0,
    )


def run_safe_episode(
    algorithm: str | Callable[..., SearchResult],
    engine: GameEngine,
    *,
    max_turns: int = 500,
    heuristic: str = "manhattan",
    seed: int | None = None,
) -> EpisodeReport:
    """Play up to max_turns on engine using safe_search and report separated outcomes."""
    safe_paths = 0
    fallbacks = 0
    wrap = not engine.config.wall_collision
    for _ in range(max_turns):
        if engine.state.game_over:
            break
        plan = safe_search(
            algorithm, engine.state, engine.config, heuristic=heuristic, seed=seed
        )
        if plan.pathfinding_success:
            safe_paths += 1
        elif plan.survival_success:
            fallbacks += 1
        if plan.next_move is None:
            engine.step()
            break
        move_dir = direction_to_point(
            engine.state.head, plan.next_move, engine.config.width, engine.config.height, wrap
        )
        engine.step(move_dir)
    survived = (
        not engine.state.game_over
        or engine.state.won
        or engine.state.termination_reason == "max_steps"
    )
    return EpisodeReport(
        pathfinding_success=safe_paths > 0,
        food_collected=engine.state.food_collected,
        survival_success=survived,
        steps=engine.state.steps,
        score=engine.state.score,
        termination_reason=engine.state.termination_reason,
        safe_paths_accepted=safe_paths,
        fallbacks_used=fallbacks,
    )
