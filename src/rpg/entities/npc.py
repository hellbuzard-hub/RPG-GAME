"""Friendly, non-combat characters and items lying on the ground."""

from __future__ import annotations

from dataclasses import dataclass

from rpg.data.definitions import ItemDef, NpcDef
from rpg.entities.entity import Entity


@dataclass(kw_only=True, slots=True)
class Npc(Entity):
    """A character the player can talk to."""

    definition: NpcDef

    @property
    def name(self) -> str:
        """Display name."""
        return self.definition.name


@dataclass(kw_only=True, slots=True)
class Pickup(Entity):
    """Items or gold lying in the world, collected by walking over them.

    Attributes:
        item: The item, or None for a pile of gold coins.
        quantity: How many items, or how much gold.
        warned_full: Set once the player has been told their bag is full, so the
            warning is not repeated every step while they stand on it.
    """

    item: ItemDef | None
    quantity: int
    warned_full: bool = False

    @property
    def is_gold(self) -> bool:
        """True for a pile of gold coins."""
        return self.item is None
