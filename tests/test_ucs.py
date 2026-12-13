"""Unit tests for Uniform Cost Search (FR-12, FR-16, FR-17)."""

import unittest

from algorithms import bfs, ucs
from engine.game import GameEngine
from engine.state import GameConfig


class TestUCS(unittest.TestCase):
    """Tests UCS minimum-cost pathfinding under non-uniform weights and no-path."""

    def test_prefers_cheaper_longer_path_over_expensive_short_path(self) -> None:
        """FR-12: UCS chooses lower total g(n) cost even when step count is higher."""
        cfg = GameConfig(width=6, height=5, food_count=0, seed=1)
        # Straight path (1,2)->(2,2)->(3,2) is 2 steps; detour via y=0 is 6 steps.
        engine = GameEngine(
            cfg, snake=[(1, 2), (0, 2)], food=[(3, 2)], obstacles=[(2, 3), (2, 1)]
        )
        # Make stepping through (2, 2) very costly so detour around y=0 is cheaper.
        cell_costs = {(2, 2): 20.0}
        unit_moves = {"UP": 1.0, "DOWN": 1.0, "LEFT": 1.0, "RIGHT": 1.0}

        bfs_res = bfs.search(engine.state, engine.config)
        ucs_res = ucs.search(
            engine.state, engine.config, move_costs=unit_moves, cell_costs=cell_costs
        )

        self.assertTrue(bfs_res.success)
        self.assertTrue(ucs_res.success)
        # BFS takes the 2-step path through (2, 2); UCS detours around y=0 (6 steps, cost 6).
        self.assertEqual(len(bfs_res.path), 2)
        self.assertGreater(len(ucs_res.path), len(bfs_res.path))
        self.assertNotIn((2, 2), ucs_res.path)
        self.assertEqual(ucs_res.path_cost, 6.0)

    def test_default_non_uniform_move_weights(self) -> None:
        """FR-12: Default UCS uses non-uniform directional move weights."""
        cfg = GameConfig(width=6, height=6, food_count=0, seed=1)
        engine = GameEngine(cfg, snake=[(1, 3), (0, 3)], food=[(3, 1)], obstacles=[])
        res = ucs.search(engine.state, engine.config)

        self.assertTrue(res.success)
        # 2 RIGHT (1.0 each) + 2 UP (2.0 each) = 6.0 total cost.
        self.assertEqual(len(res.path), 4)
        self.assertEqual(res.path_cost, 6.0)
        self.assertEqual(res.nodes_explored, len(res.explored_order))
        self.assertEqual(len(res.frontier_snapshots), res.nodes_explored)
        self.assertGreaterEqual(res.time_ms, 0.0)

    def test_no_path_case(self) -> None:
        """FR-12: UCS reports success=False when food cannot be reached."""
        cfg = GameConfig(width=5, height=5, food_count=0, seed=1)
        obstacles = [(0, 1), (1, 1), (1, 0)]
        engine = GameEngine(
            cfg, snake=[(2, 2), (1, 2)], food=[(0, 0)], obstacles=obstacles
        )
        res = ucs.search(engine.state, engine.config)

        self.assertFalse(res.success)
        self.assertEqual(res.path, [])
        self.assertEqual(res.path_cost, 0.0)


if __name__ == "__main__":
    unittest.main()
