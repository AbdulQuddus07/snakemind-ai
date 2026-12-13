"""Shared search data structures and grid helpers for SnakeMind AI algorithms."""

from dataclasses import dataclass, field

from engine.state import DIRECTIONS, OPPOSITE_DIRECTION, GameConfig, GameState, Point


@dataclass
class SearchResult:
    """Standard result returned by every search algorithm and agent."""

    path: list[Point]
    explored_order: list[Point]
    frontier_snapshots: list[list[Point]]
    nodes_explored: int
    path_cost: float
    time_ms: float
    success: bool
    algorithm: str = ""
    goal: Point | None = None
    parent_map: dict[Point, Point | None] = field(default_factory=dict)
    costs: dict[Point, dict[str, float]] = field(default_factory=dict)


def resolve_goals(state: GameState, goal: Point | None = None) -> set[Point]:
    """Return the target goal set from an explicit goal or current food."""
    if goal is not None:
        return {goal}
    return set(state.food)


def is_wrapped(state: GameState, config: GameConfig | None) -> bool:
    """Return True if wall collisions are disabled so edges wrap around."""
    return config is not None and not config.wall_collision


def _blocked_body(state: GameState, config: GameConfig | None) -> set[Point]:
    """Return snake body segments that block movement during static search."""
    if config is not None and not config.self_collision:
        return set()
    # Tail vacates on the next step unless growth is pending.
    return set(state.snake[:-1]) if state.pending_growth == 0 else set(state.snake)


def get_neighbors(
    state: GameState,
    pos: Point,
    config: GameConfig | None = None,
    *,
    blocked: set[Point] | None = None,
) -> list[tuple[str, Point]]:
    """Return legal (direction, next_point) moves from pos on the current grid."""
    wrap = is_wrapped(state, config)
    check_obstacles = config is None or config.obstacle_collision
    body = blocked if blocked is not None else _blocked_body(state, config)
    neighbors: list[tuple[str, Point]] = []
    for direction, (dx, dy) in DIRECTIONS.items():
        if (
            pos == state.head
            and len(state.snake) > 1
            and direction == OPPOSITE_DIRECTION.get(state.direction)
        ):
            continue
        nx, ny = pos[0] + dx, pos[1] + dy
        if wrap:
            nx %= state.width
            ny %= state.height
        elif not (0 <= nx < state.width and 0 <= ny < state.height):
            continue
        nxt = (nx, ny)
        if (
            pos == state.head
            and len(state.snake) > 1
            and (config is None or config.self_collision)
            and nxt == state.snake[1]
        ):
            continue
        if check_obstacles and nxt in state.obstacles:
            continue
        if nxt in body:
            continue
        neighbors.append((direction, nxt))
    return neighbors


def reconstruct_path(
    parent: dict[Point, Point | None], start: Point, goal: Point
) -> list[Point]:
    """Rebuild the move sequence [first_step, ..., goal] from parent pointers."""
    path: list[Point] = []
    cur: Point | None = goal
    while cur is not None and cur != start:
        path.append(cur)
        cur = parent.get(cur)
    path.reverse()
    return path


def heap_frontier(pq: list[tuple], closed: set[Point]) -> list[Point]:
    """Extract unique, non-closed coordinates currently in a priority queue."""
    seen: set[Point] = set()
    frontier: list[Point] = []
    for item in pq:
        node = item[-1]
        if node not in closed and node not in seen:
            seen.add(node)
            frontier.append(node)
    return frontier


def build_result(
    algorithm: str,
    t0: float,
    *,
    path: list[Point],
    explored_order: list[Point],
    frontier_snapshots: list[list[Point]],
    path_cost: float,
    success: bool,
    goal: Point | None = None,
    parent_map: dict[Point, Point | None] | None = None,
    costs: dict[Point, dict[str, float]] | None = None,
) -> SearchResult:
    """Construct a SearchResult with elapsed perf_counter timing in milliseconds."""
    import time

    return SearchResult(
        path=path,
        explored_order=explored_order,
        frontier_snapshots=frontier_snapshots,
        nodes_explored=len(explored_order),
        path_cost=path_cost,
        time_ms=(time.perf_counter() - t0) * 1000.0,
        success=success,
        algorithm=algorithm,
        goal=goal,
        parent_map=parent_map or {},
        costs=costs or {},
    )
