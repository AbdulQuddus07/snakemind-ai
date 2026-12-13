"""Selectable heuristic functions for Greedy Best-First Search and A*."""

import math
from typing import Callable

from engine.state import GameState, Point

HeuristicFn = Callable[[Point, Point, int, int, bool], float]


def _delta(a: Point, b: Point, width: int, height: int, wrap: bool) -> tuple[int, int]:
    """Compute grid axis distances, accounting for wrap-around when enabled."""
    dx = abs(a[0] - b[0])
    dy = abs(a[1] - b[1])
    if wrap and width > 0 and height > 0:
        dx = min(dx, width - dx)
        dy = min(dy, height - dy)
    return dx, dy


def manhattan(
    a: Point, b: Point, width: int = 0, height: int = 0, wrap: bool = False
) -> float:
    """Return Manhattan (L1) distance between a and b."""
    dx, dy = _delta(a, b, width, height, wrap)
    return float(dx + dy)


def euclidean(
    a: Point, b: Point, width: int = 0, height: int = 0, wrap: bool = False
) -> float:
    """Return Euclidean (L2) distance between a and b."""
    dx, dy = _delta(a, b, width, height, wrap)
    return math.hypot(dx, dy)


def chebyshev(
    a: Point, b: Point, width: int = 0, height: int = 0, wrap: bool = False
) -> float:
    """Return Chebyshev (L-infinity) distance between a and b."""
    dx, dy = _delta(a, b, width, height, wrap)
    return float(max(dx, dy))


HEURISTICS: dict[str, HeuristicFn] = {
    "manhattan": manhattan,
    "euclidean": euclidean,
    "chebyshev": chebyshev,
}


def get_heuristic(name: str = "manhattan") -> HeuristicFn:
    """Look up a heuristic function by name, raising ValueError if unknown."""
    key = name.lower()
    if key not in HEURISTICS:
        raise ValueError(f"Unknown heuristic {name!r}. Choose from {list(HEURISTICS)}.")
    return HEURISTICS[key]


def min_heuristic(
    pos: Point,
    goals: set[Point],
    heuristic_fn: HeuristicFn,
    state: GameState,
    wrap: bool,
) -> float:
    """Return the minimum heuristic estimate from pos to any target goal."""
    if not goals:
        return 0.0
    return min(heuristic_fn(pos, g, state.width, state.height, wrap) for g in goals)
