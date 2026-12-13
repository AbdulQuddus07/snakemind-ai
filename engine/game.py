"""Core Snake game engine: state transitions, collisions, seeding, and validation."""

import random
from collections.abc import Iterable

from engine.state import (
    DIRECTIONS,
    OPPOSITE_DIRECTION,
    GameConfig,
    GameState,
    Point,
    StepResult,
)


class GameEngine:
    """Manages a single Snake game instance with deterministic seeded generation."""

    def __init__(
        self,
        config: GameConfig | None = None,
        *,
        snake: list[Point] | None = None,
        food: Iterable[Point] | None = None,
        obstacles: Iterable[Point] | None = None,
    ) -> None:
        """Initialize the game engine from configuration and optional placements."""
        base_config = config or GameConfig()
        resolved_seed = (
            base_config.seed
            if base_config.seed is not None
            else random.SystemRandom().randint(0, 2**31 - 1)
        )
        self.config = GameConfig(**{**base_config.to_dict(), "seed": resolved_seed})
        self.seed: int = resolved_seed
        self._initial_snake = list(snake) if snake is not None else None
        self._initial_food = list(food) if food is not None else None
        self._initial_obstacles = set(obstacles) if obstacles is not None else None
        self._rng = random.Random(self.seed)
        self.state = self._build_state()

    def restart(self) -> GameState:
        """Restore the initial configuration, placements, and RNG seed."""
        self._rng = random.Random(self.seed)
        self.state = self._build_state()
        return self.state

    def _build_state(self) -> GameState:
        """Construct and validate the initial GameState."""
        snake = (
            list(self._initial_snake)
            if self._initial_snake is not None
            else self._build_default_snake()
        )
        self._validate_snake_points(snake)
        obstacles = (
            set(self._initial_obstacles)
            if self._initial_obstacles is not None
            else self._generate_obstacles(snake)
        )
        for obs in sorted(obstacles):
            self._validate_obstacle_point(obs, snake=snake, food=[])
        state = GameState(
            width=self.config.width,
            height=self.config.height,
            snake=snake,
            direction=self.config.direction,
            obstacles=obstacles,
            seed=self.seed,
        )
        self.state = state
        self._init_food()
        return state

    def _init_food(self) -> None:
        """Populate initial food either from explicit coordinates or seeded RNG."""
        if self._initial_food is not None:
            for item in self._initial_food:
                self.place_food(item)
            return
        self.spawn_food_to_target()

    def _build_default_snake(self) -> list[Point]:
        """Create a straight initial snake centered on the grid."""
        dx, dy = DIRECTIONS[self.config.direction]
        length = self.config.initial_length
        hx, hy = self.config.width // 2, self.config.height // 2
        if dx != 0:
            if length > self.config.width:
                raise ValueError("initial_length exceeds grid width.")
            hx = max(length - 1, hx) if dx > 0 else min(self.config.width - length, hx)
        else:
            if length > self.config.height:
                raise ValueError("initial_length exceeds grid height.")
            hy = max(length - 1, hy) if dy > 0 else min(self.config.height - length, hy)
        return [(hx - i * dx, hy - i * dy) for i in range(length)]

    def _generate_obstacles(self, snake: list[Point]) -> set[Point]:
        """Sample seeded obstacles avoiding the snake and one cell ahead of head."""
        target = (
            self.config.obstacle_count
            if self.config.obstacle_count is not None
            else int(self.config.width * self.config.height * self.config.obstacle_density)
        )
        if target <= 0:
            return set()
        snake_set = set(snake)
        dx, dy = DIRECTIONS[self.config.direction]
        ahead = (snake[0][0] + dx, snake[0][1] + dy)
        candidates = [
            (x, y)
            for y in range(self.config.height)
            for x in range(self.config.width)
            if (x, y) not in snake_set and (x, y) != ahead
        ]
        if target > len(candidates) and ahead not in snake_set and self._in_bounds(ahead):
            candidates.append(ahead)
        count = min(target, len(candidates))
        return set(self._rng.sample(candidates, count))

    def _in_bounds(self, point: Point) -> bool:
        """Return True if point is inside the configured grid."""
        return 0 <= point[0] < self.config.width and 0 <= point[1] < self.config.height

    def validate_point(self, point: Point) -> None:
        """Raise ValueError if point lies outside grid boundaries."""
        if not self._in_bounds(point):
            raise ValueError(
                f"Point {point} is out of bounds for {self.config.width}x{self.config.height}."
            )

    def _validate_snake_points(self, snake: list[Point]) -> None:
        """Validate snake structure independent of existing obstacles or food."""
        if not snake:
            raise ValueError("Snake must have at least one segment.")
        seen: set[Point] = set()
        for pt in snake:
            self.validate_point(pt)
            if pt in seen:
                raise ValueError(f"Duplicate snake segment at {pt}.")
            seen.add(pt)

    def _validate_obstacle_point(
        self, point: Point, *, snake: list[Point], food: list[Point]
    ) -> None:
        """Validate obstacle placement against bounds, snake, and food."""
        self.validate_point(point)
        if point in snake:
            raise ValueError(f"Cannot place obstacle on snake at {point}.")
        if point in food:
            raise ValueError(f"Cannot place obstacle on food at {point}.")

    def validate_food_placement(self, point: Point) -> None:
        """Raise ValueError if food cannot be placed at point."""
        self.validate_point(point)
        if point in self.state.snake:
            raise ValueError(f"Cannot place food on snake at {point}.")
        if point in self.state.obstacles:
            raise ValueError(f"Cannot place food on obstacle at {point}.")
        if point in self.state.food:
            raise ValueError(f"Food already exists at {point}.")

    def validate_obstacle_placement(self, point: Point) -> None:
        """Raise ValueError if an obstacle cannot be placed at point."""
        self._validate_obstacle_point(
            point, snake=self.state.snake, food=self.state.food
        )

    def validate_snake_placement(self, snake: list[Point]) -> None:
        """Raise ValueError if snake placement is invalid or overlaps objects."""
        self._validate_snake_points(snake)
        for pt in snake:
            if pt in self.state.obstacles:
                raise ValueError(f"Snake cannot overlap obstacle at {pt}.")
            if pt in self.state.food:
                raise ValueError(f"Snake cannot overlap food at {pt}.")

    def place_food(self, point: Point) -> None:
        """Validate and add a food item at point."""
        self.validate_food_placement(point)
        self.state.food.append(point)

    def remove_food(self, point: Point) -> bool:
        """Remove a food item at point if present; return True if removed."""
        if point in self.state.food:
            self.state.food.remove(point)
            return True
        return False

    def place_obstacle(self, point: Point) -> None:
        """Validate and add an obstacle at point."""
        self.validate_obstacle_placement(point)
        self.state.obstacles.add(point)

    def remove_obstacle(self, point: Point) -> bool:
        """Remove an obstacle at point if present; return True if removed."""
        if point in self.state.obstacles:
            self.state.obstacles.remove(point)
            return True
        return False

    def place_snake(self, snake: list[Point], direction: str | None = None) -> None:
        """Validate and replace the snake body and optional direction."""
        self.validate_snake_placement(snake)
        if direction is not None and direction not in DIRECTIONS:
            raise ValueError(f"Invalid direction: {direction!r}.")
        self.state.snake = list(snake)
        if direction is not None:
            self.state.direction = direction

    def free_cells(self) -> list[Point]:
        """Return a deterministically sorted list of unoccupied grid cells."""
        occupied = set(self.state.snake) | self.state.obstacles | set(self.state.food)
        return [
            (x, y)
            for y in range(self.config.height)
            for x in range(self.config.width)
            if (x, y) not in occupied
        ]

    def spawn_food(self) -> Point | None:
        """Spawn one food item in a random free cell using the seeded RNG."""
        available = self.free_cells()
        if not available:
            return None
        chosen = self._rng.choice(available)
        self.state.food.append(chosen)
        return chosen

    def spawn_food_to_target(self) -> list[Point]:
        """Spawn food items until food_count is reached or no free cells remain."""
        spawned: list[Point] = []
        while len(self.state.food) < self.config.food_count:
            item = self.spawn_food()
            if item is None:
                break
            spawned.append(item)
        return spawned

    def is_board_full(self) -> bool:
        """Return True when snake and obstacles occupy every cell on the grid."""
        covered = set(self.state.snake) | self.state.obstacles
        return len(covered) >= self.config.width * self.config.height

    def set_direction(self, direction: str) -> bool:
        """Update snake direction, ignoring immediate 180-degree reversals."""
        if direction not in DIRECTIONS:
            raise ValueError(f"Invalid direction: {direction!r}.")
        if (
            len(self.state.snake) > 1
            and direction == OPPOSITE_DIRECTION[self.state.direction]
        ):
            return False
        self.state.direction = direction
        return True

    def step(self, direction: str | None = None) -> StepResult:
        """Advance the simulation by one tick and return a StepResult."""
        if direction is not None:
            self.set_direction(direction)
        if self.state.game_over:
            return self._make_result(False, False, None, 0, None)
        next_head, hit_wall = self._compute_next_head()
        if hit_wall and self.config.wall_collision:
            return self._end_game("wall_collision", collision_type="wall")
        if self.config.obstacle_collision and next_head in self.state.obstacles:
            return self._end_game("obstacle_collision", collision_type="obstacle")
        ate_food = next_head in self.state.food
        will_grow = ate_food or self.state.pending_growth > 0
        body = self.state.snake if will_grow else self.state.snake[:-1]
        if self.config.self_collision and next_head in body:
            return self._end_game("self_collision", collision_type="self")
        return self._apply_move(next_head, ate_food, will_grow)

    def _compute_next_head(self) -> tuple[Point, bool]:
        """Compute next head position, wrapping around edges when walls are off."""
        dx, dy = DIRECTIONS[self.state.direction]
        nx = self.state.head[0] + dx
        ny = self.state.head[1] + dy
        hit_wall = not self._in_bounds((nx, ny))
        if hit_wall and not self.config.wall_collision:
            nx %= self.config.width
            ny %= self.config.height
        return (nx, ny), hit_wall

    def _apply_move(self, next_head: Point, ate_food: bool, will_grow: bool) -> StepResult:
        """Commit a collision-free move, handle food/growth, and check end states."""
        self.state.snake = (
            [next_head] + self.state.snake
            if will_grow
            else [next_head] + self.state.snake[:-1]
        )
        if not ate_food and self.state.pending_growth > 0:
            self.state.pending_growth -= 1
        self.state.steps += 1
        score_delta = self._handle_food_pickup(next_head) if ate_food else 0
        if not self.state.game_over and self.config.max_steps is not None:
            if self.state.steps >= self.config.max_steps:
                self.state.game_over = True
                self.state.termination_reason = "max_steps"
        return self._make_result(
            True, ate_food, next_head if ate_food else None, score_delta, None
        )

    def _handle_food_pickup(self, pos: Point) -> int:
        """Process eating food at pos, respawn if enabled, and detect win states."""
        self.state.food.remove(pos)
        self.state.food_collected += 1
        score_delta = self.config.score_per_food
        self.state.score += score_delta
        if self.is_board_full():
            self.state.game_over = True
            self.state.won = True
            self.state.termination_reason = "board_full"
        elif self.config.respawn_food:
            self.spawn_food_to_target()
        elif not self.state.food:
            self.state.game_over = True
            self.state.won = True
            self.state.termination_reason = "won"
        return score_delta

    def _end_game(
        self, reason: str, *, won: bool = False, collision_type: str | None = None
    ) -> StepResult:
        """Mark the game over on a terminal collision without advancing the snake."""
        self.state.game_over = True
        self.state.won = won
        self.state.termination_reason = reason
        return self._make_result(False, False, None, 0, collision_type)

    def _make_result(
        self,
        moved: bool,
        ate_food: bool,
        eaten_food: Point | None,
        score_delta: int,
        collision_type: str | None,
    ) -> StepResult:
        """Build a StepResult snapshot from the current GameState."""
        return StepResult(
            moved=moved,
            ate_food=ate_food,
            eaten_food=eaten_food,
            score_delta=score_delta,
            game_over=self.state.game_over,
            won=self.state.won,
            termination_reason=self.state.termination_reason,
            collision_type=collision_type,
            head=self.state.head,
            steps=self.state.steps,
            score=self.state.score,
            food_collected=self.state.food_collected,
        )
