"""Unit tests for A* Search (FR-14, FR-16, FR-17, FR-18)."""

import unittest

from algorithms import astar, bfs
from engine.game import GameEngine
from engine.state import GameConfig


class TestAStar(unittest.TestCase):
    """Tests A* optimality vs BFS, node efficiency, heuristics, and no-path cases."""

    def test_astar_path_length_equals_bfs_on_known_and_seeded_grids(self) -> None:
        """FR-14: A* path length and cost match BFS on uniform-cost grids."""
        # Known obstacle maze.
        maze_cfg = GameConfig(width=8, height=8, food_count=0, seed=1)
        obstacles = [(3, 1), (3, 2), (3, 3), (3, 4), (5, 3), (5, 4), (5, 5)]
        maze = GameEngine(
            maze_cfg, snake=[(1, 3), (0, 3)], food=[(6, 4)], obstacles=obstacles
        )
        bfs_res = bfs.search(maze.state, maze.config)
        astar_res = astar.search(maze.state, maze.config)

        self.assertTrue(bfs_res.success)
        self.assertTrue(astar_res.success)
        self.assertEqual(len(astar_res.path), len(bfs_res.path))
        self.assertEqual(astar_res.path_cost, bfs_res.path_cost)
        self.assertLessEqual(astar_res.nodes_explored, bfs_res.nodes_explored)

        # Multiple seeded boards with random obstacles.
        for seed in (10, 21, 34, 55, 89):
            cfg = GameConfig(
                width=12, height=12, obstacle_density=0.2, food_count=1, seed=seed
            )
            eng = GameEngine(cfg)
            b = bfs.search(eng.state, eng.config)
            a = astar.search(eng.state, eng.config)
            self.assertEqual(a.success, b.success)
            if b.success:
                self.assertEqual(len(a.path), len(b.path))
                self.assertEqual(a.path_cost, b.path_cost)
                self.assertLessEqual(a.nodes_explored, b.nodes_explored)

    def test_selectable_heuristics_produce_optimal_paths(self) -> None:
        """FR-18: Manhattan, Euclidean, and Chebyshev heuristics all find optimal path."""
        cfg = GameConfig(width=10, height=10, food_count=0, seed=1)
        engine = GameEngine(
            cfg,
            snake=[(1, 4), (0, 4)],
            food=[(8, 6)],
            obstacles=[(4, 2), (4, 3), (4, 4), (4, 5)],
        )
        expected_len = len(bfs.search(engine.state, engine.config).path)
        for name in ("manhattan", "euclidean", "chebyshev"):
            res = astar.search(engine.state, engine.config, heuristic=name)
            self.assertTrue(res.success)
            self.assertEqual(len(res.path), expected_len)
            self.assertIn(res.goal, res.costs)
            self.assertGreaterEqual(res.time_ms, 0.0)

        with self.assertRaises(ValueError):
            astar.search(engine.state, engine.config, heuristic="invalid_h")

    def test_no_path_case(self) -> None:
        """FR-14: A* returns success=False and empty path when goal is unreachable."""
        cfg = GameConfig(width=6, height=6, food_count=0, seed=1)
        obstacles = [(4, 0), (4, 1), (5, 1)]
        engine = GameEngine(
            cfg, snake=[(1, 2), (0, 2)], food=[(5, 0)], obstacles=obstacles
        )
        res = astar.search(engine.state, engine.config)

        self.assertFalse(res.success)
        self.assertEqual(res.path, [])
        self.assertEqual(res.path_cost, 0.0)
        self.assertGreater(res.nodes_explored, 0)

    def test_wrap_around_board_matches_bfs(self) -> None:
        """FR-14: With wall_collision=False, A* uses wrapped Manhattan and matches BFS."""
        cfg = GameConfig(
            width=8, height=8, direction="LEFT", wall_collision=False, food_count=0, seed=1
        )
        engine = GameEngine(cfg, snake=[(0, 3), (1, 3)], food=[(7, 3)], obstacles=[])
        b = bfs.search(engine.state, engine.config)
        a = astar.search(engine.state, engine.config)

        self.assertTrue(a.success)
        self.assertEqual(a.path, [(7, 3)])
        self.assertEqual(len(a.path), len(b.path))


if __name__ == "__main__":
    unittest.main()
