"""Unit tests for Depth-First Search (FR-11, FR-16, FR-17)."""

import unittest

from algorithms import dfs
from engine.game import GameEngine
from engine.state import GameConfig, Point


def _is_valid_path(
    start: Point, path: list[Point], goal: Point, blocked: set[Point], width: int, height: int
) -> bool:
    """Verify every step in path is 4-connected, in bounds, and not blocked."""
    if not path or path[-1] != goal:
        return False
    prev = start
    for step in path:
        if not (0 <= step[0] < width and 0 <= step[1] < height):
            return False
        if step in blocked:
            return False
        if abs(step[0] - prev[0]) + abs(step[1] - prev[1]) != 1:
            return False
        prev = step
    return True


class TestDFS(unittest.TestCase):
    """Tests DFS path validity, stack exploration traces, and no-path cases."""

    def test_finds_valid_path_on_grid_with_obstacles(self) -> None:
        """FR-11: DFS returns a valid path avoiding obstacles and snake body."""
        cfg = GameConfig(width=6, height=6, food_count=0, seed=1)
        obstacles = [(2, 0), (2, 1), (2, 2), (4, 3), (4, 4)]
        snake = [(1, 1), (0, 1)]
        engine = GameEngine(cfg, snake=snake, food=[(5, 1)], obstacles=obstacles)
        res = dfs.search(engine.state, engine.config)

        self.assertTrue(res.success)
        blocked = set(obstacles) | set(snake)
        self.assertTrue(_is_valid_path((1, 1), res.path, (5, 1), blocked, 6, 6))
        self.assertEqual(res.path_cost, float(len(res.path)))
        self.assertEqual(res.explored_order[0], (1, 1))
        self.assertEqual(res.nodes_explored, len(res.explored_order))
        self.assertEqual(len(res.frontier_snapshots), res.nodes_explored)
        self.assertGreaterEqual(res.time_ms, 0.0)

    def test_no_path_when_goal_is_walled_off(self) -> None:
        """FR-11: DFS reports success=False when no valid path exists."""
        cfg = GameConfig(width=5, height=5, food_count=0, seed=1)
        obstacles = [(2, 0), (2, 1), (2, 2), (2, 3), (2, 4)]
        engine = GameEngine(
            cfg, snake=[(1, 2), (0, 2)], food=[(4, 2)], obstacles=obstacles
        )
        res = dfs.search(engine.state, engine.config)

        self.assertFalse(res.success)
        self.assertEqual(res.path, [])
        self.assertEqual(res.path_cost, 0.0)
        self.assertGreater(res.nodes_explored, 0)

    def test_no_food_returns_failure(self) -> None:
        """FR-11: DFS returns failure cleanly when no food exists on board."""
        cfg = GameConfig(width=5, height=5, food_count=0, seed=1)
        engine = GameEngine(cfg, snake=[(2, 2), (1, 2)], food=[], obstacles=[])
        res = dfs.search(engine.state, engine.config)

        self.assertFalse(res.success)
        self.assertEqual(res.nodes_explored, 0)


if __name__ == "__main__":
    unittest.main()
