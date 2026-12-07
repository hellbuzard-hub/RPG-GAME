"""The player character."""

from __future__ import annotations

from dataclasses import dataclass

from rpg.core.geometry import Vec2
from rpg.data.definitions import ClassDef
from rpg.data.loader import GameData
from rpg.entities.character import Character
from rpg.entities.stats import Progression, Stats
from rpg.systems.inventory import Equipment, Inventory


@dataclass(kw_only=True, slots=True)
class Player(Character):
    """The hero: a class, a level, an inventory and equipped gear."""

    class_def: ClassDef
    progression: Progression
    inventory: Inventory
    equipment: Equipment
    gold: int = 0

    @property
    def level(self) -> int:
        """Current character level."""
        return self.progression.level

    @property
    def base_stats(self) -> Stats:
        """Class base stats plus per-level growth, before equipment."""
        return self.class_def.base_stats + self.class_def.growth.scaled(self.level - 1)

    @property
    def stats(self) -> Stats:
        """Effective stats including equipment bonuses (speed never drops below 1)."""
        total = self.base_stats + self.equipment.bonus()
        if total.speed < 1:
            total = Stats(total.max_hp, total.attack, total.defense, 1.0, total.crit_chance)
        return total

    def gain_xp(self, amount: int) -> int:
        """Award XP. Each level gained also fully restores HP.

        Returns:
            Levels gained.
        """
        levels = self.progression.gain(amount)
        if levels:
            self.hp = self.stats.max_hp
        return levels

    @classmethod
    def create(cls, class_def: ClassDef, data: GameData, position: Vec2) -> Player:
        """Build a fresh level-1 player with the class's starting kit."""
        inventory = Inventory(data.items, data.config.inventory_slots)
        for stack in class_def.starting_items:
            inventory.add(stack.item_id, stack.quantity)
        equipment = Equipment()
        for item_id in class_def.starting_equipment:
            equipment.equip(data.items[item_id])
        player = cls(
            position=position,
            size=data.config.player_size,
            name=class_def.name,
            hp=1,
            class_def=class_def,
            progression=Progression(data.config.xp_curve),
            inventory=inventory,
            equipment=equipment,
        )
        player.hp = player.stats.max_hp
        return player
