"""Data structures for SnakeMind AI game configuration, state, and step results."""

from dataclasses import dataclass, field
from typing import Any

Point = tuple[int, int]

DIRECTIONS: dict[str, Point] = {
    "UP": (0, -1),
    "DOWN": (0, 1),
    "LEFT": (-1, 0),
    "RIGHT": (1, 0),
}

OPPOSITE_DIRECTION: dict[str, str] = {
    "UP": "DOWN",
    "DOWN": "UP",
    "LEFT": "RIGHT",
    "RIGHT": "LEFT",
}


@dataclass(frozen=True)
class GameConfig:
    """Immutable configuration controlling grid dimensions, rules, and seeding."""

    width: int = 20
    height: int = 20
    initial_length: int = 3
    direction: str = "RIGHT"
    food_count: int = 1
    respawn_food: bool = True
    obstacle_density: float = 0.0
    obstacle_count: int | None = None
    wall_collision: bool = True
    obstacle_collision: bool = True
    self_collision: bool = True
    max_steps: int | None = None
    score_per_food: int = 10
    seed: int | None = None

    def __post_init__(self) -> None:
        """Validate configuration bounds and option values."""
        if self.width < 2 or self.height < 2:
            raise ValueError("Grid width and height must be at least 2.")
        if self.initial_length < 1:
            raise ValueError("initial_length must be at least 1.")
        if self.direction not in DIRECTIONS:
            raise ValueError(f"Invalid direction: {self.direction!r}.")
        if self.food_count < 0:
            raise ValueError("food_count cannot be negative.")
        if not 0.0 <= self.obstacle_density < 1.0:
            raise ValueError("obstacle_density must be in [0.0, 1.0).")
        if self.obstacle_count is not None and self.obstacle_count < 0:
            raise ValueError("obstacle_count cannot be negative.")
        if self.max_steps is not None and self.max_steps < 1:
            raise ValueError("max_steps must be at least 1 when set.")
        if self.score_per_food < 0:
            raise ValueError("score_per_food cannot be negative.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize configuration to a JSON-compatible dictionary."""
        return {
            "width": self.width,
            "height": self.height,
            "initial_length": self.initial_length,
            "direction": self.direction,
            "food_count": self.food_count,
            "respawn_food": self.respawn_food,
            "obstacle_density": self.obstacle_density,
            "obstacle_count": self.obstacle_count,
            "wall_collision": self.wall_collision,
            "obstacle_collision": self.obstacle_collision,
            "self_collision": self.self_collision,
            "max_steps": self.max_steps,
            "score_per_food": self.score_per_food,
            "seed": self.seed,
        }


@dataclass
class GameState:
    """Mutable snapshot of the board, snake, food, obstacles, and progress."""

    width: int
    height: int
    snake: list[Point]
    direction: str
    food: list[Point] = field(default_factory=list)
    obstacles: set[Point] = field(default_factory=set)
    score: int = 0
    food_collected: int = 0
    steps: int = 0
    pending_growth: int = 0
    game_over: bool = False
    won: bool = False
    termination_reason: str | None = None
    seed: int | None = None

    @property
    def head(self) -> Point:
        """Return the snake's head coordinate."""
        return self.snake[0]

    @property
    def tail(self) -> Point:
        """Return the snake's tail coordinate."""
        return self.snake[-1]

    def in_bounds(self, point: Point) -> bool:
        """Return True if point lies inside the grid boundaries."""
        x, y = point
        return 0 <= x < self.width and 0 <= y < self.height

    def clone(self) -> "GameState":
        """Return an independent deep copy of this game state."""
        return GameState(
            width=self.width,
            height=self.height,
            snake=list(self.snake),
            direction=self.direction,
            food=list(self.food),
            obstacles=set(self.obstacles),
            score=self.score,
            food_collected=self.food_collected,
            steps=self.steps,
            pending_growth=self.pending_growth,
            game_over=self.game_over,
            won=self.won,
            termination_reason=self.termination_reason,
            seed=self.seed,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize state into a JSON-compatible dictionary."""
        return {
            "width": self.width,
            "height": self.height,
            "snake": [list(pt) for pt in self.snake],
            "direction": self.direction,
            "food": [list(pt) for pt in self.food],
            "obstacles": [list(pt) for pt in sorted(self.obstacles)],
            "score": self.score,
            "food_collected": self.food_collected,
            "steps": self.steps,
            "pending_growth": self.pending_growth,
            "game_over": self.game_over,
            "won": self.won,
            "termination_reason": self.termination_reason,
            "seed": self.seed,
        }


@dataclass(frozen=True)
class StepResult:
    """Outcome produced by a single call to GameEngine.step()."""

    moved: bool
    ate_food: bool
    eaten_food: Point | None
    score_delta: int
    game_over: bool
    won: bool
    termination_reason: str | None
    collision_type: str | None
    head: Point
    steps: int
    score: int
    food_collected: int
