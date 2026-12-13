"""Unit tests for the Stage 3 safety / survival brain (FR-20 to FR-23)."""

import unittest

from algorithms.safety import (
    can_reach_tail,
    fallback_move,
    flood_fill,
    is_path_safe,
    run_safe_episode,
    safe_search,
    simulate_path,
)
from engine.game import GameEngine
from engine.state import GameConfig


class TestSafetyBrain(unittest.TestCase):
    """Tests virtual simulation, flood fill, tail check, fallbacks, and boxed-in cases."""

    def test_virtual_simulation_does_not_mutate_real_state(self) -> None:
        """FR-20: simulate_path advances a virtual copy without mutating real state."""
        cfg = GameConfig(width=6, height=6, food_count=0, seed=1)
        engine = GameEngine(cfg, snake=[(1, 2), (0, 2)], food=[(3, 2)], obstacles=[])
        before = engine.state.to_dict()

        sim_state, ok = simulate_path(engine.state, [(2, 2), (3, 2)], engine.config)
        self.assertTrue(ok)
        self.assertEqual(sim_state.head, (3, 2))
        self.assertEqual(len(sim_state.snake), 3)
        self.assertEqual(sim_state.food_collected, 1)
        # Original game state remains completely untouched.
        self.assertEqual(engine.state.to_dict(), before)

    def test_flood_fill_counts_reachable_free_cells(self) -> None:
        """FR-21: flood_fill accurately counts reachable cells in partitioned grids."""
        cfg = GameConfig(width=5, height=5, food_count=0, seed=1)
        # Wall at x=2 splits grid into left 2x5 pocket (10 cells) and right side.
        obstacles = [(2, y) for y in range(5)]
        engine = GameEngine(cfg, snake=[(0, 0)], food=[], obstacles=obstacles)
        # Left pocket has 10 cells minus 1 snake head = 9 free cells.
        self.assertEqual(flood_fill(engine.state, config=engine.config), 9)
        self.assertEqual(flood_fill(engine.state, start=(1, 0), config=engine.config), 9)
        self.assertEqual(flood_fill(engine.state, start=(2, 0), config=engine.config), 0)

    def test_safe_path_is_accepted_across_all_algorithms(self) -> None:
        """FR-20 & FR-21: Safe path to food is accepted for BFS, DFS, UCS, Greedy, A*."""
        cfg = GameConfig(width=8, height=8, food_count=0, seed=1)
        engine = GameEngine(
            cfg, snake=[(2, 3), (1, 3), (0, 3)], food=[(5, 3)], obstacles=[]
        )
        for name in ("bfs", "dfs", "ucs", "greedy", "astar"):
            res = safe_search(name, engine.state, engine.config)
            self.assertTrue(res.raw_path_found)
            self.assertTrue(res.path_accepted)
            self.assertTrue(res.pathfinding_success)
            self.assertTrue(res.survival_success)
            self.assertEqual(res.strategy, "safe_path")
            self.assertIsNotNone(res.next_move)

    def test_full_board_winning_move_is_accepted(self) -> None:
        """FR-20: Completing the final board cell is accepted as safe."""
        cfg = GameConfig(width=2, height=2, food_count=0, seed=1)
        engine = GameEngine(
            cfg, snake=[(1, 0), (0, 0), (0, 1)], food=[(1, 1)], obstacles=[]
        )
        res = safe_search("bfs", engine.state, engine.config)
        self.assertTrue(res.pathfinding_success)
        self.assertTrue(res.survival_success)
        self.assertEqual(res.food_collected, 1)
        self.assertEqual(res.next_move, (1, 1))

    def test_unsafe_trapping_path_is_rejected(self) -> None:
        """FR-21: A path that traps the snake in a dead-end pocket is rejected."""
        cfg = GameConfig(width=5, height=5, direction="RIGHT", food_count=0, seed=1)
        # Dead-end pocket at (3, 2) -> (4, 2) walled off at y=1 and y=3.
        obstacles = [(3, 1), (4, 1), (3, 3), (4, 3)]
        engine = GameEngine(
            cfg, snake=[(2, 2), (1, 2), (0, 2)], food=[(4, 2)], obstacles=obstacles
        )
        # Verify raw BFS finds the trap, is_path_safe rejects it, and safe_search falls back.
        res = safe_search("bfs", engine.state, engine.config)
        self.assertTrue(res.raw_path_found)
        self.assertFalse(res.path_accepted)
        self.assertFalse(res.pathfinding_success)
        self.assertTrue(res.survival_success)
        self.assertEqual(res.food_collected, 0)
        self.assertEqual(res.strategy, "tail_chase")
        self.assertNotEqual(res.next_move, (3, 2))
        self.assertFalse(is_path_safe(engine.state, [(3, 2), (4, 2)], engine.config))

    def test_fallback_tail_chase_when_food_unreachable(self) -> None:
        """FR-22: Tail-chase fallback keeps snake alive when food is walled off."""
        cfg = GameConfig(width=6, height=6, direction="RIGHT", food_count=0, seed=1)
        obstacles = [(4, 0), (4, 1), (5, 1)]
        engine = GameEngine(
            cfg, snake=[(2, 2), (1, 2), (0, 2)], food=[(5, 0)], obstacles=obstacles
        )
        res = safe_search("astar", engine.state, engine.config)
        self.assertFalse(res.raw_path_found)
        self.assertFalse(res.pathfinding_success)
        self.assertTrue(res.survival_success)
        self.assertEqual(res.food_collected, 0)
        self.assertEqual(res.strategy, "tail_chase")
        self.assertIsNotNone(res.next_move)
        self.assertTrue(can_reach_tail(engine.state, engine.config))

    def test_fallback_largest_reachable_area_when_tail_unreachable(self) -> None:
        """FR-22: When both food and tail are unreachable, pick largest reachable area."""
        cfg = GameConfig(width=6, height=6, direction="UP", food_count=0, seed=1)
        # Snake body forms a vertical wall at x=1; obstacles seal tail (1, 5) off from head.
        # Moving LEFT from (1, 1) opens into x=0 column (tiny 5-cell pocket).
        # Moving RIGHT from (1, 1) opens into x=2..5 (large open area).
        snake = [(1, 1), (1, 2), (1, 3), (1, 4), (1, 5)]
        obstacles = [(0, 5), (2, 5), (1, 0), (4, 0), (4, 1), (5, 1)]
        engine = GameEngine(cfg, snake=snake, food=[(5, 0)], obstacles=obstacles)

        fb_res, strategy, area = fallback_move(engine.state, engine.config)
        self.assertEqual(strategy, "largest_area")
        self.assertTrue(fb_res.success)
        self.assertEqual(fb_res.path, [(2, 1)])
        self.assertGreater(area, 10)

        res = safe_search("bfs", engine.state, engine.config)
        self.assertFalse(res.pathfinding_success)
        self.assertTrue(res.survival_success)
        self.assertEqual(res.strategy, "largest_area")
        self.assertEqual(res.next_move, (2, 1))

    def test_fully_boxed_in_snake(self) -> None:
        """FR-22 & FR-23: Boxed-in snake reports survival_success=False and boxed_in."""
        cfg = GameConfig(width=5, height=5, direction="RIGHT", food_count=0, seed=1)
        engine = GameEngine(
            cfg,
            snake=[(2, 2), (1, 2)],
            food=[(4, 4)],
            obstacles=[(3, 2), (2, 1), (2, 3)],
        )
        res = safe_search("bfs", engine.state, engine.config)
        self.assertFalse(res.pathfinding_success)
        self.assertFalse(res.survival_success)
        self.assertEqual(res.food_collected, 0)
        self.assertEqual(res.strategy, "boxed_in")
        self.assertIsNone(res.next_move)
        self.assertEqual(res.chosen_path, [])

    def test_run_safe_episode_reports_three_metrics_separately(self) -> None:
        """FR-23: Episode report separates pathfinding, food collected, and survival."""
        # Walled-off food: pathfinding fails, food_collected=0, yet snake survives via fallback.
        cfg = GameConfig(
            width=6, height=6, direction="RIGHT", food_count=0, max_steps=12, seed=2
        )
        engine = GameEngine(
            cfg,
            snake=[(2, 2), (1, 2), (0, 2)],
            food=[(5, 0)],
            obstacles=[(4, 0), (4, 1), (5, 1)],
        )
        report = run_safe_episode("bfs", engine, max_turns=12)
        self.assertFalse(report.pathfinding_success)
        self.assertEqual(report.food_collected, 0)
        self.assertTrue(report.survival_success)
        self.assertGreater(report.fallbacks_used, 0)

        # Open board: safe pathfinding collects food and survives.
        open_cfg = GameConfig(
            width=8, height=8, food_count=1, max_steps=30, seed=5
        )
        open_engine = GameEngine(open_cfg)
        open_report = run_safe_episode("astar", open_engine, max_turns=30)
        self.assertTrue(open_report.pathfinding_success)
        self.assertGreater(open_report.food_collected, 0)
        self.assertTrue(open_report.survival_success)


if __name__ == "__main__":
    unittest.main()
