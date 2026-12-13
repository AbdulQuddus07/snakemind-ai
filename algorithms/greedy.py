"""Greedy Best-First Search planner ordered by heuristic h(n)."""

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
    """Find a path to food by always expanding the frontier node with lowest h(n)."""
    t0 = time.perf_counter()
    goals = resolve_goals(state, goal)
    if not goals:
        return build_result("greedy", t0, path=[], explored_order=[], frontier_snapshots=[], path_cost=0.0, success=False)
    h_fn, wrap = get_heuristic(heuristic), is_wrapped(state, config)
    start, counter = state.head, itertools.count()
    h0 = min_heuristic(start, goals, h_fn, state, wrap)
    # Priority queue ordered strictly by heuristic h(n).
    pq: list[tuple[float, int, Point]] = [(h0, next(counter), start)]
    visited: set[Point] = {start}
    parent: dict[Point, Point | None] = {start: None}
    costs: dict[Point, dict[str, float]] = {start: {"g": 0.0, "h": h0, "f": h0}}
    closed: set[Point] = set()
    explored_order: list[Point] = []
    snapshots: list[list[Point]] = []

    while pq:
        snapshots.append(heap_frontier(pq, closed))
        _, _, current = heapq.heappop(pq)
        closed.add(current)
        explored_order.append(current)
        if current in goals:
            path = reconstruct_path(parent, start, current)
            return build_result("greedy", t0, path=path, explored_order=explored_order, frontier_snapshots=snapshots, path_cost=float(len(path)), success=True, goal=current, parent_map=parent, costs=costs)
        # Push unseen neighbors prioritized solely by heuristic distance.
        for _, nxt in get_neighbors(state, current, config):
            if nxt not in visited:
                visited.add(nxt)
                parent[nxt] = current
                h_val = min_heuristic(nxt, goals, h_fn, state, wrap)
                g_val = costs[current]["g"] + 1.0
                costs[nxt] = {"g": g_val, "h": h_val, "f": h_val}
                heapq.heappush(pq, (h_val, next(counter), nxt))

    return build_result("greedy", t0, path=[], explored_order=explored_order, frontier_snapshots=snapshots, path_cost=0.0, success=False, parent_map=parent, costs=costs)
