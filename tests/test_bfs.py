"""Unit tests for Breadth-First Search (FR-10, FR-16, FR-17)."""

import unittest

from algorithms import bfs
from engine.game import GameEngine
from engine.state import GameConfig, Point


def _is_valid_path(
    start: Point, path: list[Point], goal: Point, obstacles: set[Point], width: int, height: int
) -> bool:
    """Verify path steps are 4-connected, in bounds, and clear of obstacles."""
    if not path or path[-1] != goal:
        return False
    prev = start
    for step in path:
        if not (0 <= step[0] < width and 0 <= step[1] < height):
            return False
        if step in obstacles:
            return False
        if abs(step[0] - prev[0]) + abs(step[1] - prev[1]) != 1:
            return False
        prev = step
    return True


class TestBFS(unittest.TestCase):
    """Tests BFS shortest-path optimality, traces, body avoidance, and no-path."""

    def test_shortest_path_on_open_grid(self) -> None:
        """FR-10: BFS returns Manhattan shortest length on an unobstructed grid."""
        cfg = GameConfig(width=8, height=8, food_count=0, seed=1)
        engine = GameEngine(cfg, snake=[(1, 2), (0, 2)], food=[(5, 5)], obstacles=[])
        res = bfs.search(engine.state, engine.config)

        self.assertTrue(res.success)
        # Manhattan distance from (1, 2) to (5, 5) is |5-1| + |5-2| = 7.
        self.assertEqual(len(res.path), 7)
        self.assertEqual(res.path_cost, 7.0)
        self.assertTrue(_is_valid_path((1, 2), res.path, (5, 5), set(), 8, 8))
        self.assertEqual(res.explored_order[0], (1, 2))
        self.assertEqual(res.nodes_explored, len(res.explored_order))
        self.assertEqual(len(res.frontier_snapshots), res.nodes_explored)
        self.assertGreaterEqual(res.time_ms, 0.0)

    def test_shortest_path_around_obstacles(self) -> None:
        """FR-10: BFS finds exact shortest detour around a wall barrier."""
        cfg = GameConfig(width=6, height=6, food_count=0, seed=1)
        # Vertical wall at x=3, y=0..3 forces detour around y=4.
        obstacles = [(3, 0), (3, 1), (3, 2), (3, 3)]
        engine = GameEngine(
            cfg, snake=[(2, 1), (1, 1)], food=[(4, 1)], obstacles=obstacles
        )
        res = bfs.search(engine.state, engine.config)

        # (2,1)->(2,2)->(2,3)->(2,4)->(3,4)->(4,4)->(4,3)->(4,2)->(4,1) = 8 steps.
        self.assertTrue(res.success)
        self.assertEqual(len(res.path), 8)
        self.assertTrue(
            _is_valid_path((2, 1), res.path, (4, 1), set(obstacles), 6, 6)
        )

    def test_no_path_when_food_is_enclosed(self) -> None:
        """FR-10: BFS reports success=False and empty path when goal is unreachable."""
        cfg = GameConfig(width=6, height=6, food_count=0, seed=1)
        obstacles = [(3, 0), (3, 1), (4, 1), (5, 1)]
        engine = GameEngine(
            cfg, snake=[(1, 1), (0, 1)], food=[(5, 0)], obstacles=obstacles
        )
        res = bfs.search(engine.state, engine.config)

        self.assertFalse(res.success)
        self.assertEqual(res.path, [])
        self.assertEqual(res.path_cost, 0.0)
        self.assertGreater(res.nodes_explored, 0)

    def test_avoids_snake_body_and_supports_wrap(self) -> None:
        """FR-10: BFS avoids snake body segments and uses wrap-around when walls are off."""
        cfg = GameConfig(
            width=6, height=6, direction="LEFT", wall_collision=False, food_count=0, seed=1
        )
        engine = GameEngine(
            cfg, snake=[(0, 2), (1, 2)], food=[(5, 2)], obstacles=[]
        )
        res = bfs.search(engine.state, engine.config)
        self.assertTrue(res.success)
        self.assertEqual(res.path, [(5, 2)])


if __name__ == "__main__":
    unittest.main()
