import pytest

from rpg.core.errors import InventoryError
from rpg.data.definitions import EquipSlot, ItemStack
from rpg.data.loader import GameData
from rpg.entities.stats import Stats
from rpg.systems.inventory import Equipment, Inventory


@pytest.fixture
def inventory(game_data: GameData) -> Inventory:
    return Inventory(game_data.items, capacity=3)


class TestInventoryAdd:
    def test_stacks_into_existing_slot(self, inventory: Inventory) -> None:
        assert inventory.add("health_potion", 3) == 0
        assert inventory.add("health_potion", 2) == 0
        assert len(inventory.slots) == 1
        assert inventory.count("health_potion") == 5

    def test_overflows_into_new_slots(self, inventory: Inventory) -> None:
        # health_potion max_stack is 10
        assert inventory.add("health_potion", 25) == 0
        assert [s.quantity for s in inventory.slots] == [10, 10, 5]

    def test_returns_leftover_when_full(self, inventory: Inventory) -> None:
        assert inventory.add("health_potion", 35) == 5
        assert inventory.count("health_potion") == 30

    def test_non_stackable_items_take_one_slot_each(self, inventory: Inventory) -> None:
        assert inventory.add("iron_sword", 4) == 1
        assert len(inventory.slots) == 3

    def test_unknown_item(self, inventory: Inventory) -> None:
        with pytest.raises(InventoryError, match="Unknown item"):
            inventory.add("excalibur")

    @pytest.mark.parametrize("quantity", [0, -3])
    def test_invalid_quantity(self, inventory: Inventory, quantity: int) -> None:
        with pytest.raises(InventoryError):
            inventory.add("health_potion", quantity)

    def test_space_for(self, inventory: Inventory) -> None:
        inventory.add("health_potion", 4)
        inventory.add("iron_sword")
        assert inventory.space_for("health_potion") == 6 + 10


class TestInventoryRemove:
    def test_remove_across_stacks(self, inventory: Inventory) -> None:
        inventory.add("health_potion", 15)
        inventory.remove("health_potion", 7)
        assert [s.quantity for s in inventory.slots] == [8]

    def test_remove_too_many_changes_nothing(self, inventory: Inventory) -> None:
        inventory.add("health_potion", 2)
        with pytest.raises(InventoryError, match="only 2 held"):
            inventory.remove("health_potion", 3)
        assert inventory.count("health_potion") == 2

    def test_empty_slots_are_dropped(self, inventory: Inventory) -> None:
        inventory.add("slime_gel", 1)
        inventory.remove("slime_gel")
        assert inventory.slots == ()

    def test_slot_at_bounds(self, inventory: Inventory) -> None:
        with pytest.raises(InventoryError, match="No item in slot 0"):
            inventory.slot_at(0)


class TestInventoryExchange:
    def test_swaps_items(self, inventory: Inventory) -> None:
        inventory.add("slime_gel", 5)
        inventory.exchange([ItemStack("slime_gel", 3)], [ItemStack("greater_potion", 2)])
        assert inventory.count("slime_gel") == 2
        assert inventory.count("greater_potion") == 2

    def test_freed_space_is_reused(self, inventory: Inventory) -> None:
        inventory.add("iron_sword", inventory.capacity - 1)
        inventory.add("slime_gel", 3)
        inventory.exchange([ItemStack("slime_gel", 3)], [ItemStack("chainmail", 1)])
        assert inventory.count("chainmail") == 1
        assert inventory.count("slime_gel") == 0

    def test_failure_changes_nothing(self, inventory: Inventory) -> None:
        inventory.add("iron_sword", inventory.capacity - 1)
        inventory.add("slime_gel", 3)
        before = [(s.item.id, s.quantity) for s in inventory.slots]
        with pytest.raises(InventoryError, match="Not enough room"):
            inventory.exchange(
                [ItemStack("slime_gel", 2)], [ItemStack("chainmail", 1)]
            )  # gel stack survives, so no slot frees up
        assert [(s.item.id, s.quantity) for s in inventory.slots] == before

    def test_missing_items_change_nothing(self, inventory: Inventory) -> None:
        inventory.add("slime_gel", 1)
        with pytest.raises(InventoryError, match="only 1 held"):
            inventory.exchange([ItemStack("slime_gel", 2)], [])
        assert inventory.count("slime_gel") == 1


class TestEquipment:
    def test_equip_returns_previous(self, game_data: GameData) -> None:
        eq = Equipment()
        assert eq.equip(game_data.items["rusty_sword"]) is None
        previous = eq.equip(game_data.items["iron_sword"])
        assert previous is game_data.items["rusty_sword"]
        assert eq.get(EquipSlot.WEAPON) is game_data.items["iron_sword"]

    def test_bonus_sums_all_slots(self, game_data: GameData) -> None:
        eq = Equipment()
        eq.equip(game_data.items["iron_sword"])
        eq.equip(game_data.items["chainmail"])
        assert eq.bonus() == Stats(max_hp=15, attack=6, defense=5, speed=-10, crit_chance=0.05)

    def test_cannot_equip_consumable(self, game_data: GameData) -> None:
        with pytest.raises(InventoryError, match="cannot be equipped"):
            Equipment().equip(game_data.items["health_potion"])

    def test_unequip(self, game_data: GameData) -> None:
        eq = Equipment()
        eq.equip(game_data.items["leather_armor"])
        assert eq.unequip(EquipSlot.ARMOR) is game_data.items["leather_armor"]
        assert eq.unequip(EquipSlot.ARMOR) is None
