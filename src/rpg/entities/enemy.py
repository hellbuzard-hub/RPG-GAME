"""Hostile creatures."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from rpg.core.geometry import Vec2
from rpg.data.definitions import EnemyDef
from rpg.entities.character import Character
from rpg.entities.stats import Stats


class AiState(StrEnum):
    """What an enemy is currently doing."""

    IDLE = "idle"
    CHASE = "chase"
    WINDUP = "windup"
    RETURN = "return"


@dataclass(kw_only=True, slots=True)
class Enemy(Character):
    """An enemy instance spawned from an :class:`EnemyDef`.

    Attributes:
        definition: The template this enemy was built from.
        home: Spawn point it wanders back to when it loses interest.
        state: Current AI state.
        windup_left: Seconds until a telegraphed attack lands (WINDUP state).
        spawn_id: Index of the map placement this enemy came from (-1 if none),
            used to remember defeated enemies across saves.
    """

    definition: EnemyDef
    home: Vec2
    state: AiState = AiState.IDLE
    windup_left: float = 0.0
    wander_target: Vec2 | None = field(default=None)
    wander_wait: float = 0.0
    spawn_id: int = -1

    @property
    def stats(self) -> Stats:
        """Enemies use their definition's stats unchanged."""
        return self.definition.stats

    @property
    def knockback_resist(self) -> float:
        """Taken from the enemy's definition."""
        return self.definition.knockback_resist

    @classmethod
    def spawn(cls, definition: EnemyDef, position: Vec2, spawn_id: int = -1) -> Enemy:
        """Create a full-health enemy at ``position``."""
        return cls(
            position=position,
            size=definition.size,
            name=definition.name,
            hp=definition.stats.max_hp,
            definition=definition,
            home=position,
            spawn_id=spawn_id,
        )
