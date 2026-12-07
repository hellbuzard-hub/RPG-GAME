"""Pure damage calculation.

Formula::

    base   = attack^2 / (attack + defense)      # diminishing returns on defense
    damage = base * uniform(1 - variance, 1 + variance)
    damage *= crit_multiplier                   # on a critical hit
    damage = max(round(damage), minimum)

Defense never fully negates an attack, and doubling defense against a fixed
attack roughly halves its effect rather than zeroing it out.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from rpg.data.definitions import GameConfig


@dataclass(frozen=True, slots=True)
class DamageRules:
    """Global tuning for the damage formula."""

    crit_multiplier: float = 1.5
    variance: float = 0.0
    minimum: int = 1

    def __post_init__(self) -> None:
        if self.crit_multiplier < 1:
            raise ValueError("crit_multiplier must be >= 1")
        if not 0 <= self.variance < 1:
            raise ValueError("variance must be in [0, 1)")
        if self.minimum < 0:
            raise ValueError("minimum must be >= 0")

    @classmethod
    def from_config(cls, config: GameConfig) -> DamageRules:
        """Build rules from the game configuration."""
        return cls(config.crit_multiplier, config.damage_variance, config.minimum_damage)


@dataclass(frozen=True, slots=True)
class DamageResult:
    """The outcome of one damage roll."""

    amount: int
    critical: bool


def base_damage(attack: int, defense: int) -> float:
    """Damage before variance and crits: ``attack^2 / (attack + defense)``."""
    if attack < 0 or defense < 0:
        raise ValueError("attack and defense must be non-negative")
    if attack == 0:
        return 0.0
    return attack * attack / (attack + defense)


def calculate_damage(
    attack: int,
    defense: int,
    crit_chance: float,
    rules: DamageRules,
    rng: random.Random,
) -> DamageResult:
    """Roll damage for a single hit.

    Args:
        attack: Attacker's attack stat.
        defense: Defender's defense stat.
        crit_chance: Probability (clamped to 0-1) of a critical hit.
        rules: Global damage tuning.
        rng: Random source; pass a seeded instance for reproducible results.

    Returns:
        The rolled damage and whether it was a critical hit.
    """
    damage = base_damage(attack, defense)
    if rules.variance:
        damage *= rng.uniform(1 - rules.variance, 1 + rules.variance)
    critical = rng.random() < max(0.0, min(crit_chance, 1.0))
    if critical:
        damage *= rules.crit_multiplier
    return DamageResult(max(round(damage), rules.minimum), critical)
