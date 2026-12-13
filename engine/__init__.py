"""Game engine package for SnakeMind AI."""

from engine.game import GameEngine
from engine.state import (
    DIRECTIONS,
    OPPOSITE_DIRECTION,
    GameConfig,
    GameState,
    Point,
    StepResult,
)

__all__ = [
    "DIRECTIONS",
    "OPPOSITE_DIRECTION",
    "GameConfig",
    "GameEngine",
    "GameState",
    "Point",
    "StepResult",
]
