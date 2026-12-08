"""Random equipment: a base item, a rarity tier and rolled affixes.

A generated item is built in four steps:

1. **Rarity**: weighted by ``itemgen.json``. ``luck`` multiplies the weight of
   each tier above common by ``(1 + luck) ** tier``, so luck favours the best
   tiers most.
2. **Base**: a weapon or armor type unlocked at this item level (e.g. a
   longsword from level 3), weighted.
3. **Affixes**: the rarity decides how many. Each is a distinct named stat bonus
   allowed on that kind of item, e.g. "Keen" (+crit) or "of the Bear" (+HP).
4. **Stats**: every roll is ``uniform(low, high) + per_level * (level - 1)``.
   The rarity's ``power`` then scales positive stats; penalties such as heavy
   armor's speed loss are not scaled.

The result is an ordinary :class:`~rpg.data.definitions.ItemDef` with a
unique id, so the inventory, equipment and saves need nothing special.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

from rpg.data.definitions import (
    AffixDef,
    AffixPosition,
    ItemBaseDef,
    ItemDef,
    ItemGenTables,
    ItemKind,
    Rarity,
    StatRoll,
)
from rpg.entities.stats import Stats

GENERATED_PREFIX = "gen-"
"""Ids of generated items start with this, so they never clash with content ids."""
VALUE_PER_AFFIX = 8
VALUE_PER_LEVEL = 0.15

_RARITY_ORDER = tuple(Rarity)


def is_generated(item: ItemDef) -> bool:
    """True if ``item`` was made by the generator rather than defined in content."""
    return item.id.startswith(GENERATED_PREFIX)


class ItemGenerator:
    """Rolls random weapons and armor from the item generation tables."""

    def __init__(self, tables: ItemGenTables, rng: random.Random) -> None:
        """Create a generator drawing randomness from ``rng``."""
        self._tables = tables
        self._rng = rng

    def roll_rarity(self, luck: float = 0.0) -> Rarity:
        """Pick a rarity tier; higher ``luck`` favours better tiers."""
        weights = [
            self._tables.rarities[r].weight * (1 + luck) ** tier
            for tier, r in enumerate(_RARITY_ORDER)
        ]
        return self._rng.choices(_RARITY_ORDER, weights)[0]

    def generate(
        self,
        level: int,
        *,
        kind: ItemKind | None = None,
        rarity: Rarity | None = None,
        luck: float = 0.0,
    ) -> ItemDef:
        """Create a new random item.

        Args:
            level: Item level (at least 1); unlocks bases and affixes and scales stats.
            kind: Force a weapon or armor; any equipment kind if None.
            rarity: Force a rarity; rolled with ``luck`` if None.
            luck: Bonus to the rarity roll.

        Raises:
            ValueError: If ``level`` is below 1 or no base fits ``kind`` at ``level``.
        """
        if level < 1:
            raise ValueError("Item level must be at least 1")
        rng = self._rng
        rarity = rarity or self.roll_rarity(luck)
        tier = self._tables.rarities[rarity]
        base = self._pick_base(level, kind)
        affixes = self._pick_affixes(base.kind, level, rng.randint(*tier.affixes))

        totals = dict.fromkeys(("max_hp", "attack", "defense", "speed", "crit_chance"), 0.0)
        for roll in (*base.stats, *(a.roll for a in affixes)):
            totals[roll.stat] += self._roll(roll, level)
        bonus = Stats(
            max_hp=_scaled_int(totals["max_hp"], tier.power),
            attack=_scaled_int(totals["attack"], tier.power),
            defense=_scaled_int(totals["defense"], tier.power),
            speed=float(_scaled_int(totals["speed"], tier.power)),
            crit_chance=round(_scaled(totals["crit_chance"], tier.power), 3),
        )
        value = (base.value + VALUE_PER_AFFIX * len(affixes)) * (1 + VALUE_PER_LEVEL * (level - 1))
        name = self._name(base, affixes, rarity)
        return ItemDef(
            id=f"{GENERATED_PREFIX}{base.id}-{rng.getrandbits(40):010x}",
            name=name,
            kind=base.kind,
            description=self._description(base, rarity, level, name),
            value=max(1, round(value * tier.value)),
            bonus=bonus,
            rarity=rarity,
            icon=base.icon,
            level=level,
        )

    # --- steps -------------------------------------------------------------------

    def _pick_base(self, level: int, kind: ItemKind | None) -> ItemBaseDef:
        candidates = [
            b
            for b in self._tables.bases.values()
            if b.min_level <= level and (kind is None or b.kind is kind)
        ]
        if not candidates:
            raise ValueError(f"No item base available for {kind or 'any kind'} at level {level}")
        return self._weighted(candidates, [b.weight for b in candidates])

    def _pick_affixes(self, kind: ItemKind, level: int, count: int) -> list[AffixDef]:
        pool = [
            a for a in self._tables.affixes.values() if kind in a.kinds and a.min_level <= level
        ]
        chosen: list[AffixDef] = []
        while pool and len(chosen) < count:
            affix = self._weighted(pool, [a.weight for a in pool])
            chosen.append(affix)
            pool.remove(affix)
        return chosen

    def _roll(self, roll: StatRoll, level: int) -> float:
        return self._rng.uniform(roll.low, roll.high) + roll.per_level * (level - 1)

    def _weighted[T](self, options: Sequence[T], weights: Sequence[float]) -> T:
        if sum(weights) <= 0:
            return self._rng.choice(options)
        return self._rng.choices(options, weights)[0]

    def _name(self, base: ItemBaseDef, affixes: list[AffixDef], rarity: Rarity) -> str:
        if rarity is Rarity.LEGENDARY:
            first = self._rng.choice(self._tables.legendary_first)
            second = self._rng.choice(self._tables.legendary_second)
            return first + second
        prefix = next((a.name for a in affixes if a.position is AffixPosition.PREFIX), None)
        suffix = next((a.name for a in affixes if a.position is AffixPosition.SUFFIX), None)
        return " ".join(part for part in (prefix, base.name, suffix) if part)

    def _description(self, base: ItemBaseDef, rarity: Rarity, level: int, name: str) -> str:
        tier = self._tables.rarities[rarity].name
        if rarity is Rarity.LEGENDARY:
            noun = base.name.lower()
            return f"A legendary {noun} of level {level}. They say {name} chose its bearer."
        return f"A level {level} {tier.lower()} {base.name.lower()}."


def _scaled(value: float, power: float) -> float:
    """Boost bonuses by ``power``; leave penalties as they are."""
    return value * power if value > 0 else value


def _scaled_int(value: float, power: float) -> int:
    return round(_scaled(value, power))
