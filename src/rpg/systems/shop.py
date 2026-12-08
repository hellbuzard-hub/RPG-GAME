"""Merchants: buying, selling, buyback and randomly generated stock.

A shop sells two kinds of goods:

* **Staples** from ``shops.json``: content items in unlimited supply.
* **Random gear** from the item generator, one of each, at the player's
  level. The gear is restocked whenever the player has gained a level since
  the last stock, or on demand for a fee (a "reroll").

Anything the player sells goes to a short **buyback** list and can be bought
back for what the shop paid, so a mistaken sale can be undone.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from rpg.core.errors import ShopError
from rpg.data.definitions import ItemDef, ItemKind, ShopDef
from rpg.entities.player import Player
from rpg.systems.itemgen import ItemGenerator

BUYBACK_LIMIT = 8


@dataclass(frozen=True, slots=True)
class ShopEntry:
    """Something on sale: the item, its price, and how many are left (None = unlimited)."""

    item: ItemDef
    price: int
    quantity: int | None


@dataclass(slots=True)
class ShopState:
    """The saveable part of a shop."""

    stock_level: int = 0
    gear: list[ItemDef] = field(default_factory=list)
    buyback: list[tuple[ItemDef, int]] = field(default_factory=list)


class Shop:
    """One merchant's goods and prices."""

    def __init__(
        self,
        definition: ShopDef,
        items: Mapping[str, ItemDef],
        generator: ItemGenerator,
        state: ShopState | None = None,
    ) -> None:
        """Open a shop.

        Args:
            definition: The shop's data.
            items: Content item definitions, for the staple stock.
            generator: Makes the random gear.
            state: Saved stock to resume from.
        """
        self.definition = definition
        self._staples = [items[item_id] for item_id in definition.stock]
        self._generator = generator
        self._state = state or ShopState()

    @property
    def name(self) -> str:
        """The shop's display name."""
        return self.definition.name

    # --- prices ------------------------------------------------------------------

    def buy_price(self, item: ItemDef) -> int:
        """What the shop charges for ``item``."""
        return max(1, round(item.value * self.definition.buy_markup))

    def sell_price(self, item: ItemDef) -> int:
        """What the shop pays for one ``item`` (0 if it's worthless)."""
        return round(item.value * self.definition.sell_rate)

    def reroll_price(self, player_level: int) -> int:
        """What it costs to reroll the random gear right now."""
        return self.definition.reroll_cost * player_level

    # --- stock -------------------------------------------------------------------

    def stock(self) -> list[ShopEntry]:
        """Everything for sale: staples first, then random gear."""
        staples = [ShopEntry(item, self.buy_price(item), None) for item in self._staples]
        gear = [ShopEntry(item, self.buy_price(item), 1) for item in self._state.gear]
        return staples + gear

    def buyback(self) -> list[ShopEntry]:
        """Recently sold items, most recent first, at the price the shop paid."""
        return [
            ShopEntry(item, self.sell_price(item), quantity)
            for item, quantity in self._state.buyback
        ]

    def restock_if_due(self, player_level: int) -> bool:
        """Roll new random gear if the player has levelled up since the last stock.

        Returns:
            True if the gear was restocked.
        """
        if player_level <= self._state.stock_level:
            return False
        self._roll_gear(player_level)
        return True

    def reroll(self, player: Player) -> int:
        """Pay to replace the random gear now. Returns the gold spent.

        Raises:
            ShopError: If this shop has no random gear or the player can't pay.
        """
        if not self.definition.random_items:
            raise ShopError(f"{self.name} has nothing more in the back")
        price = self.reroll_price(player.level)
        self._charge(player, price)
        self._roll_gear(player.level)
        return price

    def _roll_gear(self, level: int) -> None:
        kinds = (ItemKind.WEAPON, ItemKind.ARMOR)
        self._state.gear = [
            self._generator.generate(level, kind=kinds[i % 2], luck=self.definition.luck)
            for i in range(self.definition.random_items)
        ]
        self._state.stock_level = level

    # --- trading -----------------------------------------------------------------

    def buy(self, player: Player, index: int) -> ShopEntry:
        """Buy one of entry ``index`` of :meth:`stock`.

        Raises:
            ShopError: If the index is invalid, the player can't pay, or their
                bag is full. Nothing changes.
        """
        entries = self.stock()
        entry = self._entry(entries, index)
        self._purchase(player, entry)
        if entry.quantity is not None:
            self._state.gear.remove(entry.item)
        return entry

    def buy_back(self, player: Player, index: int) -> ShopEntry:
        """Buy back one of entry ``index`` of :meth:`buyback`.

        Raises:
            ShopError: As for :meth:`buy`.
        """
        entry = self._entry(self.buyback(), index)
        self._purchase(player, entry)
        item, quantity = self._state.buyback[index]
        if quantity > 1:
            self._state.buyback[index] = (item, quantity - 1)
        else:
            del self._state.buyback[index]
        return entry

    def sell(self, player: Player, slot_index: int) -> tuple[ItemDef, int]:
        """Sell one item from inventory slot ``slot_index``.

        Returns:
            The item sold and the gold received.

        Raises:
            ShopError: If the slot is empty or the item is worthless.
        """
        inventory = player.inventory
        if not 0 <= slot_index < len(inventory.slots):
            raise ShopError("Nothing to sell there")
        item = inventory.slots[slot_index].item
        price = self.sell_price(item)
        if price <= 0:
            raise ShopError(f"{self.name} won't buy {item.name}")
        inventory.remove(item.id)
        player.gold += price
        self._remember_sale(item)
        return item, price

    def _remember_sale(self, item: ItemDef) -> None:
        buyback = self._state.buyback
        for i, (held, quantity) in enumerate(buyback):
            if held.id == item.id and quantity < item.max_stack:
                buyback.pop(i)
                buyback.insert(0, (held, quantity + 1))
                return
        buyback.insert(0, (item, 1))
        del buyback[BUYBACK_LIMIT:]

    def _purchase(self, player: Player, entry: ShopEntry) -> None:
        if player.inventory.space_for_item(entry.item) < 1:
            raise ShopError("Your bag is full")
        self._charge(player, entry.price)
        player.inventory.add_item(entry.item)

    @staticmethod
    def _charge(player: Player, price: int) -> None:
        if player.gold < price:
            raise ShopError(f"You need {price - player.gold} more gold")
        player.gold -= price

    @staticmethod
    def _entry(entries: list[ShopEntry], index: int) -> ShopEntry:
        if not 0 <= index < len(entries):
            raise ShopError("Nothing for sale there")
        return entries[index]

    def snapshot(self) -> ShopState:
        """A copy of the saveable state."""
        state = self._state
        return ShopState(state.stock_level, list(state.gear), list(state.buyback))
