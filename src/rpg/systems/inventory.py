"""Slot-based inventory with item stacking, plus an equipment loadout."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from rpg.core.errors import InventoryError
from rpg.data.definitions import EquipSlot, ItemDef, ItemStack
from rpg.entities.stats import Stats


@dataclass(slots=True)
class InventorySlot:
    """A stack of one item type occupying one inventory slot."""

    item: ItemDef
    quantity: int


class Inventory:
    """A fixed number of slots, each holding a stack of up to ``item.max_stack`` items."""

    def __init__(self, item_defs: Mapping[str, ItemDef], capacity: int) -> None:
        if capacity < 1:
            raise ValueError("Inventory capacity must be at least 1")
        self._defs = item_defs
        self.capacity = capacity
        self._slots: list[InventorySlot] = []

    @property
    def slots(self) -> tuple[InventorySlot, ...]:
        """A read-only view of the occupied slots, in order."""
        return tuple(self._slots)

    def _definition(self, item_id: str) -> ItemDef:
        try:
            return self._defs[item_id]
        except KeyError:
            raise InventoryError(f"Unknown item '{item_id}'") from None

    @staticmethod
    def _check_quantity(quantity: int) -> None:
        if quantity < 1:
            raise InventoryError("Quantity must be at least 1")

    def count(self, item_id: str) -> int:
        """Total quantity of ``item_id`` across all slots."""
        return sum(s.quantity for s in self._slots if s.item.id == item_id)

    def space_for(self, item_id: str) -> int:
        """How many more of ``item_id`` would fit."""
        return self.space_for_item(self._definition(item_id))

    def space_for_item(self, item: ItemDef) -> int:
        """How many more of ``item`` would fit."""
        top_up = sum(item.max_stack - s.quantity for s in self._slots if s.item.id == item.id)
        free_slots = self.capacity - len(self._slots)
        return top_up + free_slots * item.max_stack

    def add(self, item_id: str, quantity: int = 1) -> int:
        """Add items by id, topping up existing stacks before opening new slots.

        Args:
            item_id: Id of the item to add.
            quantity: How many to add (at least 1).

        Returns:
            The quantity that did *not* fit (0 if everything was added).

        Raises:
            InventoryError: If the item id is unknown or the quantity is invalid.
        """
        return self.add_item(self._definition(item_id), quantity)

    def add_item(self, item: ItemDef, quantity: int = 1) -> int:
        """Add ``quantity`` of ``item``, which need not be a known content item.

        Use this for generated items, which aren't in the content definitions.

        Returns:
            The quantity that did *not* fit (0 if everything was added).

        Raises:
            InventoryError: If the quantity is invalid.
        """
        self._check_quantity(quantity)
        remaining = quantity
        for slot in self._slots:
            if remaining == 0:
                break
            if slot.item.id == item.id and slot.quantity < item.max_stack:
                moved = min(item.max_stack - slot.quantity, remaining)
                slot.quantity += moved
                remaining -= moved
        while remaining > 0 and len(self._slots) < self.capacity:
            moved = min(item.max_stack, remaining)
            self._slots.append(InventorySlot(item, moved))
            remaining -= moved
        return remaining

    def remove(self, item_id: str, quantity: int = 1) -> None:
        """Remove items, taking from the last stacks first.

        Raises:
            InventoryError: If fewer than ``quantity`` are held. Nothing is removed.
        """
        self._check_quantity(quantity)
        held = self.count(item_id)
        if held < quantity:
            raise InventoryError(f"Cannot remove {quantity} '{item_id}': only {held} held")
        remaining = quantity
        for slot in reversed(self._slots):
            if remaining == 0:
                break
            if slot.item.id == item_id:
                taken = min(slot.quantity, remaining)
                slot.quantity -= taken
                remaining -= taken
        self._slots = [s for s in self._slots if s.quantity > 0]

    def exchange(self, take: Sequence[ItemStack], give: Sequence[ItemStack]) -> None:
        """Remove ``take`` and add ``give`` as one all-or-nothing operation.

        Space freed by ``take`` can be used by ``give``.

        Raises:
            InventoryError: If something in ``take`` isn't held or ``give``
                doesn't fit. The inventory is left unchanged.
        """
        saved = [InventorySlot(s.item, s.quantity) for s in self._slots]
        try:
            for stack in take:
                self.remove(stack.item_id, stack.quantity)
            for stack in give:
                if self.add(stack.item_id, stack.quantity):
                    raise InventoryError("Not enough room in the inventory")
        except InventoryError:
            self._slots = saved
            raise

    def slot_at(self, index: int) -> InventorySlot:
        """Return the slot at ``index``.

        Raises:
            InventoryError: If ``index`` is not an occupied slot.
        """
        if not 0 <= index < len(self._slots):
            raise InventoryError(f"No item in slot {index}")
        return self._slots[index]

    def clear(self) -> None:
        """Remove everything."""
        self._slots.clear()


class Equipment:
    """The items a character is wearing or wielding, one per :class:`EquipSlot`."""

    def __init__(self) -> None:
        self._equipped: dict[EquipSlot, ItemDef] = {}

    def get(self, slot: EquipSlot) -> ItemDef | None:
        """The item in ``slot``, if any."""
        return self._equipped.get(slot)

    def equip(self, item: ItemDef) -> ItemDef | None:
        """Equip ``item`` in its slot.

        Returns:
            The item previously in that slot, if any.

        Raises:
            InventoryError: If the item cannot be equipped.
        """
        if item.slot is None:
            raise InventoryError(f"'{item.name}' cannot be equipped")
        previous = self._equipped.get(item.slot)
        self._equipped[item.slot] = item
        return previous

    def unequip(self, slot: EquipSlot) -> ItemDef | None:
        """Empty ``slot`` and return what was in it."""
        return self._equipped.pop(slot, None)

    def items(self) -> dict[EquipSlot, ItemDef]:
        """A copy of the current loadout."""
        return dict(self._equipped)

    def bonus(self) -> Stats:
        """Combined stat bonus of everything equipped."""
        total = Stats()
        for item in self._equipped.values():
            total = total + item.bonus
        return total
