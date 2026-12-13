"""A* Search planner ordered by f(n) = g(n) + h(n) with Manhattan default."""

import heapq
import itertools
import time

from algorithms.base import (
    SearchResult,
    build_result,
    get_neighbors,
    heap_frontier,
    is_wrapped,
    reconstruct_path,
    resolve_goals,
)
from algorithms.heuristics import get_heuristic, min_heuristic
from engine.state import GameConfig, GameState, Point


def search(
    state: GameState,
    config: GameConfig | None = None,
    *,
    goal: Point | None = None,
    heuristic: str = "manhattan",
) -> SearchResult:
    """Find an optimal path using f(n) = g(n) + h(n) on a min-heap."""
    t0 = time.perf_counter()
    goals = resolve_goals(state, goal)
    if not goals:
        return build_result("astar", t0, path=[], explored_order=[], frontier_snapshots=[], path_cost=0.0, success=False)
    h_fn, wrap = get_heuristic(heuristic), is_wrapped(state, config)
    start, counter = state.head, itertools.count()
    h0 = min_heuristic(start, goals, h_fn, state, wrap)
    # Priority queue ordered by (f, h, tie_breaker, node).
    pq: list[tuple[float, float, int, Point]] = [(h0, h0, next(counter), start)]
    best_g: dict[Point, float] = {start: 0.0}
    parent: dict[Point, Point | None] = {start: None}
    costs: dict[Point, dict[str, float]] = {start: {"g": 0.0, "h": h0, "f": h0}}
    closed: set[Point] = set()
    explored_order: list[Point] = []
    snapshots: list[list[Point]] = []

    while pq:
        snapshots.append(heap_frontier(pq, closed))
        _, _, _, current = heapq.heappop(pq)
        if current in closed:
            continue
        closed.add(current)
        explored_order.append(current)
        if current in goals:
            path = reconstruct_path(parent, start, current)
            return build_result("astar", t0, path=path, explored_order=explored_order, frontier_snapshots=snapshots, path_cost=best_g[current], success=True, goal=current, parent_map=parent, costs=costs)
        # Relax neighbors when a strictly lower g(n) path is found.
        for _, nxt in get_neighbors(state, current, config):
            new_g = best_g[current] + 1.0
            if nxt not in best_g or new_g < best_g[nxt]:
                best_g[nxt] = new_g
                h_val = min_heuristic(nxt, goals, h_fn, state, wrap)
                f_val = new_g + h_val
                parent[nxt] = current
                costs[nxt] = {"g": new_g, "h": h_val, "f": f_val}
                heapq.heappush(pq, (f_val, h_val, next(counter), nxt))

    return build_result("astar", t0, path=[], explored_order=explored_order, frontier_snapshots=snapshots, path_cost=0.0, success=False, parent_map=parent, costs=costs)
