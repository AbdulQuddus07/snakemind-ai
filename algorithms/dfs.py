"""Depth-First Search (DFS) path planner for SnakeMind AI."""

import time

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
    """Find any valid path from snake head to food using an explicit LIFO stack."""
    t0 = time.perf_counter()
    goals = resolve_goals(state, goal)
    if not goals:
        return build_result("dfs", t0, path=[], explored_order=[], frontier_snapshots=[], path_cost=0.0, success=False)
    start = state.head
    # Initialize LIFO stack, visited set, parent pointers, and search traces.
    stack: list[Point] = [start]
    visited: set[Point] = {start}
    parent: dict[Point, Point | None] = {start: None}
    explored_order: list[Point] = []
    snapshots: list[list[Point]] = []

    while stack:
        # Record stack frontier before popping the deepest node.
        snapshots.append(list(stack))
        current = stack.pop()
        explored_order.append(current)
        if current in goals:
            path = reconstruct_path(parent, start, current)
            return build_result("dfs", t0, path=path, explored_order=explored_order, frontier_snapshots=snapshots, path_cost=float(len(path)), success=True, goal=current, parent_map=parent)
        # Push unvisited legal neighbors onto the stack.
        for _, nxt in get_neighbors(state, current, config):
            if nxt not in visited:
                visited.add(nxt)
                parent[nxt] = current
                stack.append(nxt)

    return build_result("dfs", t0, path=[], explored_order=explored_order, frontier_snapshots=snapshots, path_cost=0.0, success=False, parent_map=parent)
