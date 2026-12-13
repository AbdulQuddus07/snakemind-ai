"""Random baseline agent selecting uniformly among legal neighbor moves."""

import random
import time

from algorithms.base import SearchResult, build_result, get_neighbors
from engine.state import GameConfig, GameState, Point


def search(
    state: GameState,
    config: GameConfig | None = None,
    *,
    goal: Point | None = None,
    seed: int | None = None,
    rng: random.Random | None = None,
) -> SearchResult:
    """Choose a random legal one-step move from the snake's current head."""
    del goal  # Random agent ignores target food and picks any legal step.
    t0 = time.perf_counter()
    # Gather legal adjacent cells from the current snake head.
    neighbors = get_neighbors(state, state.head, config)
    if not neighbors:
        return build_result("random", t0, path=[], explored_order=[], frontier_snapshots=[], path_cost=0.0, success=False)
    # Pick one legal neighbor using the supplied or seeded RNG.
    chooser = rng if rng is not None else random.Random(seed)
    frontier = [pt for _, pt in neighbors]
    _, chosen = chooser.choice(neighbors)
    return build_result(
        "random",
        t0,
        path=[chosen],
        explored_order=[chosen],
        frontier_snapshots=[frontier],
        path_cost=1.0,
        success=True,
        goal=chosen,
        parent_map={state.head: None, chosen: state.head},
    )
