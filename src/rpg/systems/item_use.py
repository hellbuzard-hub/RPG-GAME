"""Using, equipping and unequipping items from the player's inventory."""

from __future__ import annotations

from rpg.core.errors import InventoryError
from rpg.data.definitions import EquipSlot, ItemDef, ItemKind
from rpg.entities.player import Player


def use_item(player: Player, index: int) -> str:
    """Use the item in inventory slot ``index``.

    Consumables are drunk, weapons and armor are equipped (swapping out the
    current piece), and materials cannot be used.

    Returns:
        A short message describing what happened, for the UI.

    Raises:
        InventoryError: If the slot is empty or the item cannot be used now.
            The player's state is left unchanged.
    """
    item = player.inventory.slot_at(index).item
    if item.kind is ItemKind.CONSUMABLE:
        if player.hp >= player.stats.max_hp:
            raise InventoryError("Already at full health")
        restored = player.heal(item.heal)
        player.inventory.remove(item.id)
        return f"Used {item.name} (+{restored} HP)"
    if item.slot is not None:
        return _equip(player, item)
    raise InventoryError(f"{item.name} can't be used")


def _equip(player: Player, item: ItemDef) -> str:
    """Equip ``item`` from the inventory, returning any displaced piece to it."""
    inventory, equipment = player.inventory, player.equipment
    assert item.slot is not None
    previous = equipment.get(item.slot)
    inventory.remove(item.id)
    if previous is not None and inventory.space_for_item(previous) < 1:
        inventory.add_item(item)  # always fits: we just freed its space
        raise InventoryError(f"No room to swap out {previous.name}")
    equipment.equip(item)
    if previous is not None:
        inventory.add_item(previous)
    player.clamp_hp()
    return f"Equipped {item.name}"


def unequip(player: Player, slot: EquipSlot) -> str:
    """Move the item in ``slot`` back into the inventory.

    Raises:
        InventoryError: If the slot is empty or the inventory is full.
    """
    item = player.equipment.get(slot)
    if item is None:
        raise InventoryError(f"Nothing equipped as {slot.value}")
    if player.inventory.space_for_item(item) < 1:
        raise InventoryError("Inventory is full")
    player.equipment.unequip(slot)
    player.inventory.add_item(item)
    player.clamp_hp()
    return f"Unequipped {item.name}"
