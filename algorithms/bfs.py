"""Breadth-First Search (BFS) shortest-path planner for SnakeMind AI."""

import time
from collections import deque

from algorithms.base import (
    SearchResult,
    build_result,
    get_neighbors,
    reconstruct_path,
    resolve_goals,
)
from engine.state import GameConfig, GameState, Point


def search(
    state: GameState, config: GameConfig | None = None, *, goal: Point | None = None
) -> SearchResult:
    """Find the shortest unweighted path from snake head to food using a FIFO queue."""
    t0 = time.perf_counter()
    goals = resolve_goals(state, goal)
    if not goals:
        return build_result("bfs", t0, path=[], explored_order=[], frontier_snapshots=[], path_cost=0.0, success=False)
    start = state.head
    # Initialize FIFO queue, visited set, parent pointers, and search traces.
    queue: deque[Point] = deque([start])
    visited: set[Point] = {start}
    parent: dict[Point, Point | None] = {start: None}
    explored_order: list[Point] = []
    snapshots: list[list[Point]] = []

    while queue:
        # Record current frontier before popping the shallowest node.
        snapshots.append(list(queue))
        current = queue.popleft()
        explored_order.append(current)
        if current in goals:
            path = reconstruct_path(parent, start, current)
            return build_result("bfs", t0, path=path, explored_order=explored_order, frontier_snapshots=snapshots, path_cost=float(len(path)), success=True, goal=current, parent_map=parent)
        # Expand unvisited legal neighbors and enqueue them at the back.
        for _, nxt in get_neighbors(state, current, config):
            if nxt not in visited:
                visited.add(nxt)
                parent[nxt] = current
                queue.append(nxt)

    return build_result("bfs", t0, path=[], explored_order=explored_order, frontier_snapshots=snapshots, path_cost=0.0, success=False, parent_map=parent)
