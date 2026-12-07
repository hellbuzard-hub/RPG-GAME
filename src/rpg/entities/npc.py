"""Friendly, non-combat characters and items lying on the ground."""

from __future__ import annotations

from dataclasses import dataclass

from rpg.data.definitions import NpcDef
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
    """A stack of items dropped in the world, collected by walking over it.

    Attributes:
        item_id: Item this pickup contains.
        quantity: How many.
        warned_full: Set once the player has been told their bag is full, so the
            warning is not repeated every step while they stand on it.
    """

    item_id: str
    quantity: int
    warned_full: bool = False
