"""Character statistics and experience-based progression."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Stats:
    """An immutable bundle of combat statistics.

    Stats are additive, so base stats, per-level growth and equipment bonuses
    can be combined with ``+``.

    Attributes:
        max_hp: Maximum hit points.
        attack: Raw offensive power.
        defense: Flat damage reduction.
        speed: Movement speed in pixels per second.
        crit_chance: Probability (0-1) that an attack is a critical hit.
    """

    max_hp: int = 0
    attack: int = 0
    defense: int = 0
    speed: float = 0.0
    crit_chance: float = 0.0

    def __add__(self, other: Stats) -> Stats:
        return Stats(
            max_hp=self.max_hp + other.max_hp,
            attack=self.attack + other.attack,
            defense=self.defense + other.defense,
            speed=self.speed + other.speed,
            crit_chance=self.crit_chance + other.crit_chance,
        )

    def scaled(self, factor: int) -> Stats:
        """Return these stats multiplied by a whole-number ``factor`` (e.g. levels gained)."""
        return Stats(
            max_hp=self.max_hp * factor,
            attack=self.attack * factor,
            defense=self.defense * factor,
            speed=self.speed * factor,
            crit_chance=self.crit_chance * factor,
        )


@dataclass(frozen=True, slots=True)
class XpCurve:
    """Experience required per level: ``round(base * level ** exponent)``.

    Attributes:
        base: XP needed to go from level 1 to level 2.
        exponent: Growth rate of the curve.
        max_level: Level cap; no XP is gained beyond it.
    """

    base: int
    exponent: float
    max_level: int

    def __post_init__(self) -> None:
        if self.base <= 0 or self.exponent <= 0 or self.max_level < 1:
            raise ValueError("XpCurve requires positive base/exponent and max_level >= 1")

    def required(self, level: int) -> int:
        """Return the XP needed to advance from ``level`` to ``level + 1``."""
        return round(self.base * math.pow(level, self.exponent))


@dataclass(slots=True)
class Progression:
    """Tracks a character's level and the XP accumulated toward the next level."""

    curve: XpCurve
    level: int = 1
    xp: int = 0

    @property
    def is_max_level(self) -> bool:
        """True once the level cap has been reached."""
        return self.level >= self.curve.max_level

    def xp_to_next_level(self) -> int:
        """Return the XP still needed to level up (0 at the level cap)."""
        if self.is_max_level:
            return 0
        return self.curve.required(self.level) - self.xp

    def gain(self, amount: int) -> int:
        """Add XP, levelling up as many times as it allows.

        Args:
            amount: Non-negative XP to award.

        Returns:
            The number of levels gained.

        Raises:
            ValueError: If ``amount`` is negative.
        """
        if amount < 0:
            raise ValueError("XP amount must be non-negative")
        levels_gained = 0
        self.xp += amount
        while not self.is_max_level and self.xp >= self.curve.required(self.level):
            self.xp -= self.curve.required(self.level)
            self.level += 1
            levels_gained += 1
        if self.is_max_level:
            self.xp = 0
        return levels_gained
