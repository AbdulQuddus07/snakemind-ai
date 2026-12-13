"""Search algorithms package and registry for SnakeMind AI."""

from typing import Callable

from algorithms import astar, bfs, dfs, greedy, random_agent, ucs
from algorithms.base import SearchResult
from algorithms.heuristics import HEURISTICS, get_heuristic
from engine.state import GameConfig, GameState, Point

AlgorithmFn = Callable[..., SearchResult]

ALGORITHMS: dict[str, AlgorithmFn] = {
    "bfs": bfs.search,
    "dfs": dfs.search,
    "ucs": ucs.search,
    "greedy": greedy.search,
    "astar": astar.search,
    "random": random_agent.search,
}


def run_algorithm(
    name: str,
    state: GameState,
    config: GameConfig | None = None,
    *,
    goal: Point | None = None,
    heuristic: str = "manhattan",
    seed: int | None = None,
) -> SearchResult:
    """Run a named search algorithm on the given game state and config."""
    key = name.lower()
    if key not in ALGORITHMS:
        raise ValueError(f"Unknown algorithm {name!r}. Choose from {list(ALGORITHMS)}.")
    if key in ("greedy", "astar"):
        return ALGORITHMS[key](state, config, goal=goal, heuristic=heuristic)
    if key == "random":
        return ALGORITHMS[key](state, config, goal=goal, seed=seed)
    return ALGORITHMS[key](state, config, goal=goal)


__all__ = [
    "ALGORITHMS",
    "HEURISTICS",
    "SearchResult",
    "astar",
    "bfs",
    "dfs",
    "get_heuristic",
    "greedy",
    "random_agent",
    "run_algorithm",
    "ucs",
]
