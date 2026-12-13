"""Uniform Cost Search (UCS) weighted-path planner for SnakeMind AI."""

import heapq
import itertools
import time

from algorithms.base import (
    SearchResult,
    build_result,
    get_neighbors,
    heap_frontier,
    reconstruct_path,
    resolve_goals,
)
from engine.state import GameConfig, GameState, Point

DEFAULT_MOVE_COSTS: dict[str, float] = {"UP": 2.0, "DOWN": 2.0, "LEFT": 1.0, "RIGHT": 1.0}


def search(
    state: GameState,
    config: GameConfig | None = None,
    *,
    goal: Point | None = None,
    move_costs: dict[str, float] | None = None,
    cell_costs: dict[Point, float] | None = None,
) -> SearchResult:
    """Find the lowest-cost path ordered by cumulative g(n) via a min-heap."""
    t0 = time.perf_counter()
    goals = resolve_goals(state, goal)
    if not goals:
        return build_result("ucs", t0, path=[], explored_order=[], frontier_snapshots=[], path_cost=0.0, success=False)
    weights = move_costs or DEFAULT_MOVE_COSTS
    start, counter = state.head, itertools.count()
    # Min-heap entries are (g_cost, tie_breaker, point).
    pq: list[tuple[float, int, Point]] = [(0.0, next(counter), start)]
    best_g: dict[Point, float] = {start: 0.0}
    parent: dict[Point, Point | None] = {start: None}
    costs: dict[Point, dict[str, float]] = {start: {"g": 0.0, "h": 0.0, "f": 0.0}}
    closed: set[Point] = set()
    explored_order: list[Point] = []
    snapshots: list[list[Point]] = []

    while pq:
        snapshots.append(heap_frontier(pq, closed))
        g, _, current = heapq.heappop(pq)
        if current in closed:
            continue
        closed.add(current)
        explored_order.append(current)
        if current in goals:
            path = reconstruct_path(parent, start, current)
            return build_result("ucs", t0, path=path, explored_order=explored_order, frontier_snapshots=snapshots, path_cost=g, success=True, goal=current, parent_map=parent, costs=costs)
        # Relax edges using cell override cost or directional move weight.
        for direction, nxt in get_neighbors(state, current, config):
            step = cell_costs[nxt] if cell_costs and nxt in cell_costs else weights.get(direction, 1.0)
            new_g = g + step
            if nxt not in best_g or new_g < best_g[nxt]:
                best_g[nxt] = new_g
                parent[nxt] = current
                costs[nxt] = {"g": new_g, "h": 0.0, "f": new_g}
                heapq.heappush(pq, (new_g, next(counter), nxt))

    return build_result("ucs", t0, path=[], explored_order=explored_order, frontier_snapshots=snapshots, path_cost=0.0, success=False, parent_map=parent, costs=costs)
