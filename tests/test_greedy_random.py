"""Unit tests for Greedy Best-First Search, Random Agent, and dispatcher."""

import unittest

from algorithms import greedy, random_agent, run_algorithm
from engine.game import GameEngine
from engine.state import GameConfig


class TestGreedyAndRandom(unittest.TestCase):
    """Tests Greedy Best-First Search, Random Agent, and run_algorithm()."""

    def test_greedy_finds_path_and_handles_no_path(self) -> None:
        """FR-13 & FR-18: Greedy finds valid path with selectable heuristic or reports failure."""
        cfg = GameConfig(width=8, height=8, food_count=0, seed=1)
        engine = GameEngine(
            cfg, snake=[(1, 1), (0, 1)], food=[(6, 5)], obstacles=[(3, 1), (3, 2)]
        )
        res = greedy.search(engine.state, engine.config, heuristic="euclidean")
        self.assertTrue(res.success)
        self.assertEqual(res.path[-1], (6, 5))
        self.assertGreater(res.nodes_explored, 0)
        self.assertEqual(len(res.frontier_snapshots), res.nodes_explored)

        blocked = GameEngine(
            cfg,
            snake=[(1, 1), (0, 1)],
            food=[(7, 7)],
            obstacles=[(6, 7), (7, 6), (6, 6)],
        )
        fail_res = greedy.search(blocked.state, blocked.config)
        self.assertFalse(fail_res.success)
        self.assertEqual(fail_res.path, [])

    def test_random_agent_legal_moves_and_trapped_case(self) -> None:
        """FR-15: Random Agent picks a legal move deterministically or fails if trapped."""
        cfg = GameConfig(width=5, height=5, food_count=0, seed=1)
        engine = GameEngine(cfg, snake=[(2, 2), (1, 2)], food=[(4, 4)], obstacles=[])
        r1 = random_agent.search(engine.state, engine.config, seed=7)
        r2 = random_agent.search(engine.state, engine.config, seed=7)
        self.assertTrue(r1.success)
        self.assertEqual(len(r1.path), 1)
        self.assertEqual(r1.path, r2.path)
        self.assertNotEqual(r1.path[0], (1, 2))

        trapped = GameEngine(
            cfg,
            snake=[(0, 0), (1, 0)],
            food=[(4, 4)],
            obstacles=[(0, 1)],
        )
        trapped_res = random_agent.search(trapped.state, trapped.config, seed=7)
        self.assertFalse(trapped_res.success)
        self.assertEqual(trapped_res.path, [])

    def test_run_algorithm_dispatcher(self) -> None:
        """All six registered algorithms run through run_algorithm()."""
        cfg = GameConfig(width=8, height=8, seed=3)
        engine = GameEngine(cfg)
        for name in ("bfs", "dfs", "ucs", "greedy", "astar", "random"):
            res = run_algorithm(name, engine.state, engine.config, seed=3)
            self.assertTrue(res.success)
            self.assertGreater(res.nodes_explored, 0)
        with self.assertRaises(ValueError):
            run_algorithm("unknown", engine.state, engine.config)


if __name__ == "__main__":
    unittest.main()
