"""Unit tests for wall, obstacle, and self-collision detection and toggles (FR-03)."""

import unittest

from engine.game import GameEngine
from engine.state import GameConfig


class TestCollisions(unittest.TestCase):
    """Verifies wall, obstacle, and self-collision toggles and edge cases."""

    def test_wall_collision_enabled(self) -> None:
        """FR-03: Hitting any grid boundary ends the game when wall_collision=True."""
        for direction, snake in [
            ("RIGHT", [(4, 2), (3, 2)]),
            ("LEFT", [(0, 2), (1, 2)]),
            ("UP", [(2, 0), (2, 1)]),
            ("DOWN", [(2, 4), (2, 3)]),
        ]:
            cfg = GameConfig(
                width=5,
                height=5,
                direction=direction,
                wall_collision=True,
                food_count=0,
                seed=1,
            )
            engine = GameEngine(cfg, snake=snake, food=[], obstacles=[])
            res = engine.step()
            self.assertTrue(res.game_over)
            self.assertFalse(res.moved)
            self.assertFalse(res.won)
            self.assertEqual(res.collision_type, "wall")
            self.assertEqual(res.termination_reason, "wall_collision")
            self.assertEqual(engine.state.head, snake[0])

    def test_wall_collision_disabled_wraps_around(self) -> None:
        """FR-03: With wall_collision=False, snake wraps across all four edges."""
        cases = [
            ("RIGHT", [(4, 2), (3, 2)], (0, 2)),
            ("LEFT", [(0, 2), (1, 2)], (4, 2)),
            ("UP", [(2, 0), (2, 1)], (2, 4)),
            ("DOWN", [(2, 4), (2, 3)], (2, 0)),
        ]
        for direction, snake, expected_head in cases:
            cfg = GameConfig(
                width=5,
                height=5,
                direction=direction,
                wall_collision=False,
                food_count=0,
                seed=1,
            )
            engine = GameEngine(cfg, snake=snake, food=[], obstacles=[])
            res = engine.step()
            self.assertFalse(res.game_over)
            self.assertTrue(res.moved)
            self.assertIsNone(res.collision_type)
            self.assertEqual(engine.state.head, expected_head)

    def test_obstacle_collision_enabled_and_disabled(self) -> None:
        """FR-03: Obstacle collision ends game when ON and passes through when OFF."""
        cfg_on = GameConfig(
            width=6, height=6, obstacle_collision=True, food_count=0, seed=1
        )
        e_on = GameEngine(
            cfg_on, snake=[(2, 2), (1, 2)], food=[], obstacles=[(3, 2)]
        )
        res_on = e_on.step("RIGHT")
        self.assertTrue(res_on.game_over)
        self.assertFalse(res_on.moved)
        self.assertEqual(res_on.collision_type, "obstacle")
        self.assertEqual(res_on.termination_reason, "obstacle_collision")

        cfg_off = GameConfig(
            width=6, height=6, obstacle_collision=False, food_count=0, seed=1
        )
        e_off = GameEngine(
            cfg_off, snake=[(2, 2), (1, 2)], food=[], obstacles=[(3, 2)]
        )
        res_off = e_off.step("RIGHT")
        self.assertFalse(res_off.game_over)
        self.assertTrue(res_off.moved)
        self.assertEqual(e_off.state.head, (3, 2))

    def test_self_collision_enabled_and_disabled(self) -> None:
        """FR-03: Self collision ends game when ON and allows overlap when OFF."""
        # Snake curled into a U-shape so moving UP hits segment (2, 1).
        snake = [(2, 2), (3, 2), (3, 1), (2, 1), (1, 1), (1, 2)]

        cfg_on = GameConfig(
            width=6, height=6, direction="LEFT", self_collision=True, food_count=0, seed=1
        )
        e_on = GameEngine(cfg_on, snake=snake, food=[], obstacles=[])
        res_on = e_on.step("UP")
        self.assertTrue(res_on.game_over)
        self.assertFalse(res_on.moved)
        self.assertEqual(res_on.collision_type, "self")
        self.assertEqual(res_on.termination_reason, "self_collision")

        cfg_off = GameConfig(
            width=6, height=6, direction="LEFT", self_collision=False, food_count=0, seed=1
        )
        e_off = GameEngine(cfg_off, snake=snake, food=[], obstacles=[])
        res_off = e_off.step("UP")
        self.assertFalse(res_off.game_over)
        self.assertTrue(res_off.moved)
        self.assertEqual(e_off.state.head, (2, 1))

    def test_vacating_tail_is_safe_unless_growing(self) -> None:
        """FR-03: Moving onto the tail is legal when not growing, fatal when growing."""
        # 2x2 loop: head at (1, 0), neck at (1, 1), tail at (0, 0). Moving LEFT steps onto (0, 0).
        loop_snake = [(1, 0), (1, 1), (0, 1), (0, 0)]
        cfg = GameConfig(
            width=4, height=4, direction="UP", self_collision=True, food_count=0, seed=1
        )

        # Not growing -> tail vacates (0, 0), move succeeds.
        e_safe = GameEngine(cfg, snake=loop_snake, food=[], obstacles=[])
        res_safe = e_safe.step("LEFT")
        self.assertFalse(res_safe.game_over)
        self.assertTrue(res_safe.moved)
        self.assertEqual(e_safe.state.snake, [(0, 0), (1, 0), (1, 1), (0, 1)])

        # Growing (pending_growth=1) -> tail stays at (0, 0), triggers self_collision.
        e_grow = GameEngine(cfg, snake=loop_snake, food=[], obstacles=[])
        e_grow.state.pending_growth = 1
        res_grow = e_grow.step("LEFT")
        self.assertTrue(res_grow.game_over)
        self.assertEqual(res_grow.collision_type, "self")

    def test_wrap_onto_obstacle_triggers_obstacle_collision(self) -> None:
        """FR-03: Wrapping across wall onto an obstacle still checks obstacle collision."""
        cfg = GameConfig(
            width=5,
            height=5,
            direction="RIGHT",
            wall_collision=False,
            obstacle_collision=True,
            food_count=0,
            seed=1,
        )
        engine = GameEngine(cfg, snake=[(4, 2), (3, 2)], food=[], obstacles=[(0, 2)])
        res = engine.step()
        self.assertTrue(res.game_over)
        self.assertEqual(res.collision_type, "obstacle")


if __name__ == "__main__":
    unittest.main()
