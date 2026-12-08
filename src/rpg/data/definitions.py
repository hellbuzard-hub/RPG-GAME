"""Typed, immutable definitions of game content.

Definitions are *templates* loaded from JSON (e.g. "what a goblin is"). Runtime
entities (e.g. "this goblin at (120, 80) with 4 HP left") are built from them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from rpg.entities.stats import Stats, XpCurve


class ItemKind(StrEnum):
    """Broad item categories, which decide what using an item does."""

    CONSUMABLE = "consumable"
    WEAPON = "weapon"
    ARMOR = "armor"
    MATERIAL = "material"


class EquipSlot(StrEnum):
    """Equipment slots a character can fill."""

    WEAPON = "weapon"
    ARMOR = "armor"


class Rarity(StrEnum):
    """How special an item is. Generated items roll a rarity; content items are common."""

    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"


Color = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class ItemDef:
    """Everything about an item.

    Most items come from ``items.json``. Generated items (see
    :mod:`rpg.systems.itemgen`) are ``ItemDef`` instances too, each with its
    own unique id, so the inventory, equipment and saves treat both alike.

    Attributes:
        icon: Art id to draw this item with; defaults to the item's own id.
        level: Item level of a generated item (0 for content items).
    """

    id: str
    name: str
    kind: ItemKind
    description: str
    max_stack: int = 1
    value: int = 0
    heal: int = 0
    bonus: Stats = field(default_factory=Stats)
    rarity: Rarity = Rarity.COMMON
    icon: str | None = None
    level: int = 0

    @property
    def icon_id(self) -> str:
        """The art id to draw this item with."""
        return self.icon or self.id

    @property
    def slot(self) -> EquipSlot | None:
        """The equipment slot this item occupies, or None if it cannot be equipped."""
        if self.kind is ItemKind.WEAPON:
            return EquipSlot.WEAPON
        if self.kind is ItemKind.ARMOR:
            return EquipSlot.ARMOR
        return None


@dataclass(frozen=True, slots=True)
class ItemStack:
    """A quantity of a single item type, used in data definitions."""

    item_id: str
    quantity: int


@dataclass(frozen=True, slots=True)
class ClassDef:
    """Template for a playable character class."""

    id: str
    name: str
    description: str
    base_stats: Stats
    growth: Stats
    color: Color
    starting_items: tuple[ItemStack, ...] = ()
    starting_equipment: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class LootEntry:
    """One possible drop: ``chance`` (0-1) to drop between ``min_qty`` and ``max_qty``."""

    item_id: str
    chance: float
    min_qty: int = 1
    max_qty: int = 1


@dataclass(frozen=True, slots=True)
class GearDrop:
    """An enemy's chance to drop a randomly generated weapon or armor piece.

    Attributes:
        chance: Probability (0-1) of a drop per kill.
        level: Item level of the generated piece.
        luck: Raises the odds of better rarities (0 = normal).
    """

    chance: float
    level: int
    luck: float = 0.0


@dataclass(frozen=True, slots=True)
class EnemyDef:
    """Template for an enemy type, including its AI tuning.

    ``knockback_resist`` (0-1) is the fraction of knockback ignored: heavy
    enemies can't be stun-locked by repeated hits.
    """

    id: str
    name: str
    stats: Stats
    xp_reward: int
    size: int
    color: Color
    aggro_radius: float
    attack_range: float
    attack_cooldown: float
    knockback_resist: float = 0.0
    loot: tuple[LootEntry, ...] = ()
    gold: tuple[int, int] = (0, 0)
    gear: GearDrop | None = None


@dataclass(frozen=True, slots=True)
class NpcDef:
    """Template for a friendly, talkable character."""

    id: str
    name: str
    dialogue_id: str
    color: Color


class QuestState(StrEnum):
    """Where a quest stands for the player.

    ``ACTIVE`` means accepted but not finished; ``READY`` means every objective
    is met and the quest can be handed in to its giver.
    """

    AVAILABLE = "available"
    ACTIVE = "active"
    READY = "ready"
    COMPLETED = "completed"


@dataclass(frozen=True, slots=True)
class QuestCondition:
    """A dialogue choice is only shown while a quest is in ``state``."""

    quest_id: str
    state: QuestState


@dataclass(frozen=True, slots=True)
class DialogueChoice:
    """A player response in a dialogue.

    Attributes:
        text: What the player says.
        next_node: Node to go to, or None to end the conversation.
        give_item: Optional item awarded when chosen.
        set_flag: Optional story flag set when chosen.
        hide_if_flag: Hide this choice once the named flag is set (for one-off rewards).
        start_quest: Quest accepted when chosen; the choice only shows while it is available.
        complete_quest: Quest handed in when chosen; the choice only shows while it is ready.
        if_quest: Only show this choice while a quest is in a given state.
        open_shop: Shop to open when chosen (ends the conversation).
    """

    text: str
    next_node: str | None = None
    give_item: ItemStack | None = None
    set_flag: str | None = None
    hide_if_flag: str | None = None
    start_quest: str | None = None
    complete_quest: str | None = None
    if_quest: QuestCondition | None = None
    open_shop: str | None = None


@dataclass(frozen=True, slots=True)
class DialogueNode:
    """A single line of dialogue and the choices that follow it."""

    id: str
    speaker: str
    text: str
    choices: tuple[DialogueChoice, ...] = ()


@dataclass(frozen=True, slots=True)
class DialogueTree:
    """A conversation: a set of nodes and the one it starts at."""

    id: str
    start: str
    nodes: dict[str, DialogueNode]


class ObjectiveKind(StrEnum):
    """What a quest objective asks for."""

    KILL = "kill"
    """Defeat ``count`` enemies with id ``target``, counted from the start of the game."""
    COLLECT = "collect"
    """Carry ``count`` of item ``target``; they are handed over on completion."""


@dataclass(frozen=True, slots=True)
class QuestObjective:
    """One requirement of a quest."""

    kind: ObjectiveKind
    target: str
    count: int
    text: str


@dataclass(frozen=True, slots=True)
class QuestRewards:
    """What the giver hands over when a quest is completed."""

    xp: int = 0
    gold: int = 0
    items: tuple[ItemStack, ...] = ()


@dataclass(frozen=True, slots=True)
class QuestDef:
    """Template for a quest, given and handed in at one NPC."""

    id: str
    name: str
    giver: str
    summary: str
    objectives: tuple[QuestObjective, ...]
    rewards: QuestRewards = field(default_factory=QuestRewards)


# --- random item generation ----------------------------------------------------

STAT_NAMES = ("max_hp", "attack", "defense", "speed", "crit_chance")
"""The :class:`Stats` fields that generated items may roll."""


class AffixPosition(StrEnum):
    """Where an affix's name goes: "Keen Sword" (prefix) or "Sword of the Bear" (suffix)."""

    PREFIX = "prefix"
    SUFFIX = "suffix"


@dataclass(frozen=True, slots=True)
class StatRoll:
    """A stat rolled in ``[low, high]``, plus ``per_level`` for each item level above 1."""

    stat: str
    low: float
    high: float
    per_level: float = 0.0


@dataclass(frozen=True, slots=True)
class RarityDef:
    """How a rarity tier is rolled and how much it boosts an item.

    Attributes:
        weight: Relative odds of rolling this tier.
        affixes: (min, max) number of affixes.
        power: Multiplier applied to the item's positive stats.
        value: Multiplier applied to the item's gold value.
    """

    rarity: Rarity
    name: str
    weight: float
    affixes: tuple[int, int]
    power: float
    value: float


@dataclass(frozen=True, slots=True)
class ItemBaseDef:
    """A kind of equipment generated items are built on, e.g. a longsword."""

    id: str
    name: str
    kind: ItemKind
    icon: str
    min_level: int
    weight: float
    value: int
    stats: tuple[StatRoll, ...]


@dataclass(frozen=True, slots=True)
class AffixDef:
    """A named stat bonus that can roll on generated items, e.g. "of the Bear" (+HP)."""

    id: str
    name: str
    position: AffixPosition
    kinds: tuple[ItemKind, ...]
    min_level: int
    weight: float
    roll: StatRoll


@dataclass(frozen=True, slots=True)
class ItemGenTables:
    """Everything the item generator draws from (``itemgen.json``)."""

    rarities: dict[Rarity, RarityDef]
    bases: dict[str, ItemBaseDef]
    affixes: dict[str, AffixDef]
    legendary_first: tuple[str, ...]
    legendary_second: tuple[str, ...]


# --- shops ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ShopDef:
    """A merchant's shop.

    Attributes:
        stock: Content items always for sale, in unlimited quantity.
        random_items: How many generated items are for sale at once. They are
            rerolled whenever the player has gained a level since the last stock.
        luck: Raises the odds of better rarities in the generated stock.
        buy_markup: Buy price = item value x this.
        sell_rate: Sell price = item value x this.
        reroll_cost: Gold per player level to reroll the generated stock on demand.
    """

    id: str
    name: str
    stock: tuple[str, ...]
    random_items: int = 0
    luck: float = 0.0
    buy_markup: float = 1.0
    sell_rate: float = 0.4
    reroll_cost: int = 0


@dataclass(frozen=True, slots=True)
class TileDef:
    """How a map character is drawn and whether it blocks movement.

    Attributes:
        symbol: Single character used in map rows.
        name: Human-readable name.
        color: Base colour; the renderer derives highlights and shadows from it.
        solid: Whether it blocks movement.
        style: Which painter the renderer uses (e.g. ``grass``, ``water``, ``roof``).
            Unknown styles are drawn as flat ``color``.
    """

    symbol: str
    name: str
    color: Color
    solid: bool
    style: str = "flat"


@dataclass(frozen=True, slots=True)
class Placement:
    """A definition id placed at a tile coordinate on a map."""

    def_id: str
    col: int
    row: int


@dataclass(frozen=True, slots=True)
class MapDef:
    """A tile map plus where things start on it."""

    id: str
    name: str
    rows: tuple[str, ...]
    player_start: tuple[int, int]
    enemies: tuple[Placement, ...] = ()
    npcs: tuple[Placement, ...] = ()

    @property
    def width(self) -> int:
        """Width in tiles."""
        return len(self.rows[0])

    @property
    def height(self) -> int:
        """Height in tiles."""
        return len(self.rows)


@dataclass(frozen=True, slots=True)
class GameConfig:
    """Global tuning knobs and engine settings."""

    title: str
    window_width: int
    window_height: int
    fps: int
    tile_size: int
    starting_map: str
    inventory_slots: int
    crit_multiplier: float
    damage_variance: float
    minimum_damage: int
    invulnerability_time: float
    knockback_speed: float
    knockback_time: float
    player_attack_range: float
    player_attack_cooldown: float
    player_size: int
    pickup_radius: float
    interact_radius: float
    xp_curve: XpCurve
