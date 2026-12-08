"""What enemies drop: items from their loot table, gold, and random gear."""

from __future__ import annotations

import random
from collections.abc import Mapping
from dataclasses import dataclass, field

from rpg.core.geometry import Vec2
from rpg.data.definitions import EnemyDef, ItemDef, ItemStack
from rpg.entities.enemy import Enemy
from rpg.entities.npc import Pickup
from rpg.systems.itemgen import ItemGenerator

PICKUP_SIZE = 12
SCATTER = 12


@dataclass(slots=True)
class Drops:
    """Everything one kill produced."""

    items: list[tuple[ItemDef, int]] = field(default_factory=list)
    gold: int = 0


def roll_loot(definition: EnemyDef, rng: random.Random) -> list[ItemStack]:
    """Roll each loot table entry independently and return what dropped."""
    drops = []
    for entry in definition.loot:
        if rng.random() < entry.chance:
            drops.append(ItemStack(entry.item_id, rng.randint(entry.min_qty, entry.max_qty)))
    return drops


class LootSystem:
    """Rolls enemy drops and lays them out on the ground as pickups."""

    def __init__(
        self, items: Mapping[str, ItemDef], generator: ItemGenerator, rng: random.Random
    ) -> None:
        """Create the loot system.

        Args:
            items: Content item definitions, for loot table entries.
            generator: Makes random gear drops.
            rng: Shared random source.
        """
        self._items = items
        self._generator = generator
        self._rng = rng

    def roll(self, definition: EnemyDef) -> Drops:
        """Roll the loot table, gold and gear drop of one kill."""
        drops = Drops()
        for stack in roll_loot(definition, self._rng):
            drops.items.append((self._items[stack.item_id], stack.quantity))
        gear = definition.gear
        if gear is not None and self._rng.random() < gear.chance:
            drops.items.append((self._generator.generate(gear.level, luck=gear.luck), 1))
        low, high = definition.gold
        drops.gold = self._rng.randint(low, high) if high else 0
        return drops

    def drop(self, enemy: Enemy) -> list[Pickup]:
        """Roll an enemy's drops and scatter them around its body."""
        drops = self.roll(enemy.definition)
        pickups = [
            Pickup(position=enemy.position, size=PICKUP_SIZE, item=item, quantity=quantity)
            for item, quantity in drops.items
        ]
        if drops.gold:
            pickups.append(
                Pickup(position=enemy.position, size=PICKUP_SIZE, item=None, quantity=drops.gold)
            )
        for i, pickup in enumerate(pickups):
            pickup.position = enemy.position + Vec2((i % 3 - 1) * SCATTER, (i // 3) * SCATTER)
        return pickups
