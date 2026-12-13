"""Unit tests for GameConfig, GameState, and GameEngine (FR-01 to FR-08)."""

import unittest

from engine.game import GameEngine
from engine.state import GameConfig


class TestGameEngine(unittest.TestCase):
    """Tests grid configuration, stepping, food, seeding, end states, and validation."""

    def test_configurable_grid_and_default_state(self) -> None:
        """FR-01: Engine initializes configurable grid, snake, food, and obstacles."""
        cfg = GameConfig(
            width=12,
            height=8,
            initial_length=4,
            direction="RIGHT",
            food_count=2,
            obstacle_count=5,
            seed=42,
        )
        engine = GameEngine(cfg)
        state = engine.state
        self.assertEqual((state.width, state.height), (12, 8))
        self.assertEqual(len(state.snake), 4)
        self.assertEqual(len(state.food), 2)
        self.assertEqual(len(state.obstacles), 5)
        self.assertEqual(state.seed, 42)
        self.assertFalse(state.game_over)
        # Snake, food, and obstacles must be mutually disjoint.
        self.assertTrue(set(state.snake).isdisjoint(state.obstacles))
        self.assertTrue(set(state.snake).isdisjoint(state.food))
        self.assertTrue(set(state.food).isdisjoint(state.obstacles))

    def test_invalid_config_raises_value_error(self) -> None:
        """FR-01: Invalid grid dimensions or parameters raise ValueError."""
        with self.assertRaises(ValueError):
            GameConfig(width=1, height=10)
        with self.assertRaises(ValueError):
            GameConfig(initial_length=0)
        with self.assertRaises(ValueError):
            GameConfig(direction="NORTH")
        with self.assertRaises(ValueError):
            GameConfig(obstacle_density=1.0)
        with self.assertRaises(ValueError):
            GameConfig(max_steps=0)
        with self.assertRaises(ValueError):
            GameEngine(GameConfig(width=4, height=4, initial_length=5, direction="RIGHT"))

    def test_step_movement_and_direction_rules(self) -> None:
        """FR-02: step() moves one cell per tick and blocks 180-degree reversals."""
        cfg = GameConfig(width=10, height=10, food_count=0, seed=1)
        engine = GameEngine(cfg, snake=[(4, 5), (3, 5), (2, 5)], food=[], obstacles=[])

        res1 = engine.step()
        self.assertTrue(res1.moved)
        self.assertEqual(engine.state.snake, [(5, 5), (4, 5), (3, 5)])
        self.assertEqual(engine.state.steps, 1)

        # Immediate 180-degree reversal is ignored for snake length > 1.
        res2 = engine.step("LEFT")
        self.assertEqual(engine.state.direction, "RIGHT")
        self.assertEqual(engine.state.head, (6, 5))
        self.assertTrue(res2.moved)

        # Valid 90-degree turn works.
        res3 = engine.step("UP")
        self.assertEqual(engine.state.direction, "UP")
        self.assertEqual(engine.state.head, (6, 4))
        self.assertTrue(res3.moved)

        with self.assertRaises(ValueError):
            engine.step("DIAGONAL")

    def test_single_segment_snake_can_reverse(self) -> None:
        """FR-02: A length-1 snake has no neck and may reverse direction."""
        cfg = GameConfig(width=6, height=6, initial_length=1, food_count=0, seed=1)
        engine = GameEngine(cfg, snake=[(3, 3)], food=[], obstacles=[])
        engine.step("LEFT")
        self.assertEqual(engine.state.head, (2, 3))
        self.assertEqual(engine.state.direction, "LEFT")

    def test_eating_food_grows_snake_and_increases_score(self) -> None:
        """FR-04: Eating food increments score, food_collected, and snake length."""
        cfg = GameConfig(
            width=8, height=8, food_count=1, respawn_food=True, score_per_food=15, seed=7
        )
        engine = GameEngine(cfg, snake=[(2, 3), (1, 3)], food=[(3, 3)], obstacles=[])

        res = engine.step("RIGHT")
        self.assertTrue(res.moved)
        self.assertTrue(res.ate_food)
        self.assertEqual(res.eaten_food, (3, 3))
        self.assertEqual(res.score_delta, 15)
        self.assertEqual(engine.state.score, 15)
        self.assertEqual(engine.state.food_collected, 1)
        self.assertEqual(engine.state.snake, [(3, 3), (2, 3), (1, 3)])
        self.assertEqual(len(engine.state.food), 1)
        self.assertNotEqual(engine.state.food[0], (3, 3))

    def test_multiple_food_and_no_respawn_win(self) -> None:
        """FR-05: Multiple foods work and respawn=False wins when all are eaten."""
        cfg = GameConfig(
            width=8, height=8, food_count=2, respawn_food=False, score_per_food=10, seed=5
        )
        engine = GameEngine(
            cfg, snake=[(1, 2), (0, 2)], food=[(2, 2), (3, 2)], obstacles=[]
        )
        r1 = engine.step("RIGHT")
        self.assertTrue(r1.ate_food)
        self.assertFalse(r1.game_over)
        self.assertEqual(engine.state.food, [(3, 2)])

        r2 = engine.step("RIGHT")
        self.assertTrue(r2.ate_food)
        self.assertTrue(r2.game_over)
        self.assertTrue(r2.won)
        self.assertEqual(r2.termination_reason, "won")
        self.assertEqual(engine.state.score, 20)
        self.assertEqual(engine.state.food_collected, 2)

    def test_full_board_win_condition(self) -> None:
        """FR-06: Filling every non-obstacle cell ends the game with board_full."""
        cfg = GameConfig(width=2, height=2, food_count=1, respawn_food=True, seed=3)
        engine = GameEngine(
            cfg,
            snake=[(1, 0), (0, 0), (0, 1)],
            food=[(1, 1)],
            obstacles=[],
        )
        res = engine.step("DOWN")
        self.assertTrue(res.ate_food)
        self.assertTrue(res.game_over)
        self.assertTrue(res.won)
        self.assertEqual(res.termination_reason, "board_full")

    def test_max_steps_termination_and_post_game_over_idempotence(self) -> None:
        """FR-06: Reaching max_steps ends game and subsequent step() is a no-op."""
        cfg = GameConfig(width=10, height=10, food_count=0, max_steps=3, seed=9)
        engine = GameEngine(cfg, snake=[(2, 2), (1, 2)], food=[], obstacles=[])

        self.assertFalse(engine.step().game_over)
        self.assertFalse(engine.step().game_over)
        r3 = engine.step()
        self.assertTrue(r3.game_over)
        self.assertFalse(r3.won)
        self.assertEqual(r3.termination_reason, "max_steps")
        self.assertEqual(engine.state.steps, 3)

        # Further step() calls after game_over do not advance state.
        r4 = engine.step()
        self.assertFalse(r4.moved)
        self.assertTrue(r4.game_over)
        self.assertEqual(engine.state.steps, 3)

    def test_seeded_reproducibility_and_restart(self) -> None:
        """FR-07: Same seed and config produce identical boards, food, and restarts."""
        cfg = GameConfig(
            width=10,
            height=10,
            food_count=2,
            obstacle_density=0.15,
            seed=12345,
        )
        e1 = GameEngine(cfg)
        e2 = GameEngine(cfg)
        self.assertEqual(e1.state.to_dict(), e2.state.to_dict())

        # Play identical moves and verify food respawns match across both engines.
        moves = ["RIGHT", "UP", "UP", "LEFT", "DOWN", "RIGHT", "UP"]
        for mv in moves:
            e1.step(mv)
            e2.step(mv)
            self.assertEqual(e1.state.to_dict(), e2.state.to_dict())

        # Restart restores exact initial state and future food sequence.
        initial_snapshot = GameEngine(cfg).state.to_dict()
        e1.restart()
        self.assertEqual(e1.state.to_dict(), initial_snapshot)

        # Different seed produces a different board layout.
        e3 = GameEngine(GameConfig(width=10, height=10, obstacle_density=0.15, seed=999))
        self.assertNotEqual(e3.state.obstacles, e1.state.obstacles)

    def test_placement_validation_rejects_invalid_positions(self) -> None:
        """FR-08: Rejects out-of-bounds or overlapping snake, food, and obstacles."""
        cfg = GameConfig(width=6, height=6, food_count=0, seed=1)
        engine = GameEngine(
            cfg, snake=[(2, 2), (1, 2)], food=[(4, 4)], obstacles=[(3, 3)]
        )

        # Food on snake, obstacle, existing food, or out of bounds.
        with self.assertRaises(ValueError):
            engine.place_food((2, 2))
        with self.assertRaises(ValueError):
            engine.place_food((3, 3))
        with self.assertRaises(ValueError):
            engine.place_food((4, 4))
        with self.assertRaises(ValueError):
            engine.place_food((6, 0))

        # Obstacle on snake, food, or out of bounds.
        with self.assertRaises(ValueError):
            engine.place_obstacle((1, 2))
        with self.assertRaises(ValueError):
            engine.place_obstacle((4, 4))
        with self.assertRaises(ValueError):
            engine.place_obstacle((-1, 0))

        # Snake overlapping obstacle, food, self-duplicate, empty, or out of bounds.
        with self.assertRaises(ValueError):
            engine.place_snake([(3, 3), (3, 2)])
        with self.assertRaises(ValueError):
            engine.place_snake([(4, 4), (4, 3)])
        with self.assertRaises(ValueError):
            engine.place_snake([(0, 0), (0, 0)])
        with self.assertRaises(ValueError):
            engine.place_snake([])
        with self.assertRaises(ValueError):
            engine.place_snake([(0, 6)])

        # Valid placements and removals succeed.
        engine.place_food((0, 0))
        self.assertIn((0, 0), engine.state.food)
        self.assertTrue(engine.remove_food((0, 0)))
        self.assertFalse(engine.remove_food((0, 0)))

        engine.place_obstacle((5, 5))
        self.assertIn((5, 5), engine.state.obstacles)
        self.assertTrue(engine.remove_obstacle((5, 5)))
        self.assertFalse(engine.remove_obstacle((5, 5)))

    def test_state_clone_is_independent(self) -> None:
        """GameState.clone() creates a deep copy insulated from future steps."""
        engine = GameEngine(GameConfig(width=8, height=8, seed=11))
        snapshot = engine.state.clone()
        engine.step("UP")
        self.assertNotEqual(engine.state.head, snapshot.head)
        self.assertEqual(snapshot.steps, 0)


if __name__ == "__main__":
    unittest.main()
