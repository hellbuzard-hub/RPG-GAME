"""Load and validate game content from JSON.

Every field is type-checked, and cross-references (e.g. an enemy's loot
pointing at an item id) are checked once all files are loaded. Problems
raise :class:`~rpg.core.errors.DataError` naming the file and field, so
content mistakes are caught at startup rather than mid-game.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

from rpg.core.errors import DataError
from rpg.data.definitions import (
    STAT_NAMES,
    AffixDef,
    AffixPosition,
    ClassDef,
    DialogueChoice,
    DialogueNode,
    DialogueTree,
    EnemyDef,
    GameConfig,
    GearDrop,
    ItemBaseDef,
    ItemDef,
    ItemGenTables,
    ItemKind,
    ItemStack,
    LootEntry,
    MapDef,
    NpcDef,
    ObjectiveKind,
    Placement,
    QuestCondition,
    QuestDef,
    QuestObjective,
    QuestRewards,
    QuestState,
    Rarity,
    RarityDef,
    ShopDef,
    StatRoll,
    TileDef,
)
from rpg.data.reader import JsonReader
from rpg.entities.stats import Stats, XpCurve


@dataclass(frozen=True, slots=True)
class GameData:
    """All loaded game content, indexed by id."""

    config: GameConfig
    items: dict[str, ItemDef]
    classes: dict[str, ClassDef]
    enemies: dict[str, EnemyDef]
    npcs: dict[str, NpcDef]
    dialogues: dict[str, DialogueTree]
    tiles: dict[str, TileDef]
    maps: dict[str, MapDef]
    quests: dict[str, QuestDef]
    itemgen: ItemGenTables
    shops: dict[str, ShopDef]


# --- individual parsers ------------------------------------------------------


def parse_stats(r: JsonReader, *, allow_negative: bool = False) -> Stats:
    """Parse a stat block. Base stats must be non-negative; bonuses may be negative."""
    lo_int = None if allow_negative else 0
    lo_float = None if allow_negative else 0.0
    return Stats(
        max_hp=r.integer("max_hp", 0, minimum=lo_int),
        attack=r.integer("attack", 0, minimum=lo_int),
        defense=r.integer("defense", 0, minimum=lo_int),
        speed=r.number("speed", 0.0, minimum=lo_float),
        crit_chance=r.number("crit_chance", 0.0, minimum=lo_float),
    )


def _parse_stack(raw: Any, source: str) -> ItemStack:
    r = JsonReader(raw, source)
    return ItemStack(r.string("item"), r.integer("quantity", 1, minimum=1))


def _parse_config(r: JsonReader) -> GameConfig:
    curve = r.obj("xp_curve")
    try:
        xp_curve = XpCurve(
            base=curve.integer("base"),
            exponent=curve.number("exponent"),
            max_level=curve.integer("max_level"),
        )
    except ValueError as exc:
        raise DataError(curve.source, str(exc)) from exc
    return GameConfig(
        title=r.string("title"),
        window_width=r.integer("window_width", minimum=320),
        window_height=r.integer("window_height", minimum=240),
        fps=r.integer("fps", minimum=1),
        tile_size=r.integer("tile_size", minimum=4),
        starting_map=r.string("starting_map"),
        inventory_slots=r.integer("inventory_slots", minimum=1),
        crit_multiplier=r.number("crit_multiplier", minimum=1.0),
        damage_variance=r.number("damage_variance", minimum=0.0),
        minimum_damage=r.integer("minimum_damage", minimum=0),
        invulnerability_time=r.number("invulnerability_time", minimum=0.0),
        knockback_speed=r.number("knockback_speed", minimum=0.0),
        knockback_time=r.number("knockback_time", minimum=0.0),
        player_attack_range=r.number("player_attack_range", minimum=1.0),
        player_attack_cooldown=r.number("player_attack_cooldown", minimum=0.0),
        player_size=r.integer("player_size", minimum=1),
        pickup_radius=r.number("pickup_radius", minimum=0.0),
        interact_radius=r.number("interact_radius", minimum=0.0),
        xp_curve=xp_curve,
    )


def _parse_item(item_id: str, r: JsonReader) -> ItemDef:
    kind_raw = r.string("kind")
    try:
        kind = ItemKind(kind_raw)
    except ValueError as exc:
        raise DataError(r.source, f"unknown item kind '{kind_raw}'") from exc
    return ItemDef(
        id=item_id,
        name=r.string("name"),
        kind=kind,
        description=r.string("description", ""),
        max_stack=r.integer("max_stack", 1, minimum=1),
        value=r.integer("value", 0, minimum=0),
        heal=r.integer("heal", 0, minimum=0),
        bonus=parse_stats(r.obj("bonus", {}), allow_negative=True),
    )


def _parse_class(class_id: str, r: JsonReader) -> ClassDef:
    return ClassDef(
        id=class_id,
        name=r.string("name"),
        description=r.string("description", ""),
        base_stats=parse_stats(r.obj("base_stats")),
        growth=parse_stats(r.obj("growth")),
        color=r.color("color"),
        starting_items=tuple(
            _parse_stack(s, f"{r.source}.starting_items[{i}]")
            for i, s in enumerate(r.array("starting_items", []))
        ),
        starting_equipment=tuple(str(e) for e in r.array("starting_equipment", [])),
    )


def _parse_loot(raw: Any, source: str) -> LootEntry:
    r = JsonReader(raw, source)
    entry = LootEntry(
        item_id=r.string("item"),
        chance=r.number("chance", minimum=0.0),
        min_qty=r.integer("min", 1, minimum=1),
        max_qty=r.integer("max", 1, minimum=1),
    )
    if entry.chance > 1.0:
        raise DataError(source, "loot chance must be between 0 and 1")
    if entry.max_qty < entry.min_qty:
        raise DataError(source, "loot 'max' must be >= 'min'")
    return entry


def _fraction(r: JsonReader, key: str, default: float) -> float:
    value = r.number(key, default, minimum=0.0)
    if value > 1.0:
        raise DataError(r.source, f"field '{key}' must be between 0 and 1")
    return value


def _parse_enemy(enemy_id: str, r: JsonReader) -> EnemyDef:
    return EnemyDef(
        id=enemy_id,
        name=r.string("name"),
        stats=parse_stats(r.obj("stats")),
        xp_reward=r.integer("xp_reward", minimum=0),
        size=r.integer("size", minimum=1),
        color=r.color("color"),
        aggro_radius=r.number("aggro_radius", minimum=0.0),
        attack_range=r.number("attack_range", minimum=1.0),
        attack_cooldown=r.number("attack_cooldown", minimum=0.0),
        knockback_resist=_fraction(r, "knockback_resist", 0.0),
        loot=tuple(
            _parse_loot(raw, f"{r.source}.loot[{i}]") for i, raw in enumerate(r.array("loot", []))
        ),
        gold=_int_range(r, "gold", (0, 0)),
        gear=_parse_gear(r.obj("gear")) if r.has("gear") else None,
    )


def _int_range(r: JsonReader, key: str, default: tuple[int, int]) -> tuple[int, int]:
    if not r.has(key):
        return default
    raw = r.array(key)
    if len(raw) != 2 or not all(isinstance(v, int) and not isinstance(v, bool) for v in raw):
        raise DataError(r.source, f"field '{key}' must be [min, max] integers")
    low, high = raw
    if not 0 <= low <= high:
        raise DataError(r.source, f"field '{key}' must satisfy 0 <= min <= max")
    return low, high


def _parse_gear(r: JsonReader) -> GearDrop:
    return GearDrop(
        chance=_fraction(r, "chance", 0.0),
        level=r.integer("level", 1, minimum=1),
        luck=r.number("luck", 0.0, minimum=0.0),
    )


def _parse_npc(npc_id: str, r: JsonReader) -> NpcDef:
    return NpcDef(npc_id, r.string("name"), r.string("dialogue"), r.color("color"))


def _enum[E: (ObjectiveKind, QuestState, AffixPosition)](
    r: JsonReader, key: str, kind: type[E]
) -> E:
    raw = r.string(key)
    try:
        return kind(raw)
    except ValueError as exc:
        allowed = ", ".join(member.value for member in kind)
        raise DataError(r.source, f"field '{key}' must be one of {allowed}, not '{raw}'") from exc


def _parse_choice(raw: Any, source: str) -> DialogueChoice:
    r = JsonReader(raw, source)
    give = _parse_stack(raw["give_item"], f"{source}.give_item") if r.has("give_item") else None
    condition = None
    if r.has("if_quest"):
        c = r.obj("if_quest")
        condition = QuestCondition(c.string("quest"), _enum(c, "state", QuestState))
    return DialogueChoice(
        text=r.string("text"),
        next_node=r.opt_string("next"),
        give_item=give,
        set_flag=r.opt_string("set_flag"),
        hide_if_flag=r.opt_string("hide_if_flag"),
        start_quest=r.opt_string("start_quest"),
        complete_quest=r.opt_string("complete_quest"),
        if_quest=condition,
        open_shop=r.opt_string("open_shop"),
    )


def _parse_dialogue(dialogue_id: str, r: JsonReader) -> DialogueTree:
    nodes: dict[str, DialogueNode] = {}
    for node_id, node_r in r.obj("nodes").items():
        nodes[node_id] = DialogueNode(
            id=node_id,
            speaker=node_r.string("speaker"),
            text=node_r.string("text"),
            choices=tuple(
                _parse_choice(c, f"{node_r.source}.choices[{i}]")
                for i, c in enumerate(node_r.array("choices", []))
            ),
        )
    tree = DialogueTree(dialogue_id, r.string("start"), nodes)
    if tree.start not in nodes:
        raise DataError(r.source, f"start node '{tree.start}' does not exist")
    for node in nodes.values():
        for choice in node.choices:
            if choice.next_node is not None and choice.next_node not in nodes:
                raise DataError(
                    f"{r.source}.nodes.{node.id}",
                    f"choice leads to unknown node '{choice.next_node}'",
                )
    return tree


def _parse_quest(quest_id: str, r: JsonReader) -> QuestDef:
    objectives = []
    for i, raw in enumerate(r.array("objectives")):
        o = JsonReader(raw, f"{r.source}.objectives[{i}]")
        objectives.append(
            QuestObjective(
                kind=_enum(o, "kind", ObjectiveKind),
                target=o.string("target"),
                count=o.integer("count", 1, minimum=1),
                text=o.string("text"),
            )
        )
    if not objectives:
        raise DataError(r.source, "a quest needs at least one objective")
    rewards = r.obj("rewards", {})
    return QuestDef(
        id=quest_id,
        name=r.string("name"),
        giver=r.string("giver"),
        summary=r.string("summary"),
        objectives=tuple(objectives),
        rewards=QuestRewards(
            xp=rewards.integer("xp", 0, minimum=0),
            gold=rewards.integer("gold", 0, minimum=0),
            items=tuple(
                _parse_stack(s, f"{rewards.source}.items[{i}]")
                for i, s in enumerate(rewards.array("items", []))
            ),
        ),
    )


def _parse_roll(r: JsonReader, stat_key: str = "stat") -> StatRoll:
    stat = r.string(stat_key)
    if stat not in STAT_NAMES:
        expected = ", ".join(STAT_NAMES)
        raise DataError(r.source, f"unknown stat '{stat}' (expected one of {expected})")
    raw = r.array("range")
    numeric = all(isinstance(v, int | float) and not isinstance(v, bool) for v in raw)
    if len(raw) != 2 or not numeric:
        raise DataError(r.source, "field 'range' must be [low, high] numbers")
    low, high = float(raw[0]), float(raw[1])
    if low > high:
        raise DataError(r.source, "field 'range' must have low <= high")
    return StatRoll(stat, low, high, r.number("per_level", 0.0))


def _equipment_kind(raw: str, source: str) -> ItemKind:
    if raw not in (ItemKind.WEAPON.value, ItemKind.ARMOR.value):
        raise DataError(source, f"kind must be weapon or armor, not '{raw}'")
    return ItemKind(raw)


def _parse_itemgen(r: JsonReader) -> ItemGenTables:
    rarities: dict[Rarity, RarityDef] = {}
    for key, rr in r.obj("rarities").items():
        try:
            rarity = Rarity(key)
        except ValueError:
            raise DataError(rr.source, f"unknown rarity '{key}'") from None
        rarities[rarity] = RarityDef(
            rarity=rarity,
            name=rr.string("name"),
            weight=rr.number("weight", minimum=0.0),
            affixes=_int_range(rr, "affixes", (0, 0)),
            power=rr.number("power", 1.0, minimum=0.0),
            value=rr.number("value", 1.0, minimum=0.0),
        )
    missing = [x.value for x in Rarity if x not in rarities]
    if missing:
        raise DataError(f"{r.source}.rarities", f"missing rarities: {', '.join(missing)}")

    bases = {}
    for key, br in r.obj("bases").items():
        bases[key] = ItemBaseDef(
            id=key,
            name=br.string("name"),
            kind=_equipment_kind(br.string("kind"), br.source),
            icon=br.string("icon"),
            min_level=br.integer("min_level", 1, minimum=1),
            weight=br.number("weight", 1.0, minimum=0.0),
            value=br.integer("value", minimum=0),
            stats=tuple(
                _parse_roll(JsonReader(raw, f"{br.source}.stats[{i}]"))
                for i, raw in enumerate(br.array("stats"))
            ),
        )
    if not bases:
        raise DataError(f"{r.source}.bases", "at least one base is required")

    affixes = {}
    for key, ar in r.obj("affixes").items():
        affixes[key] = AffixDef(
            id=key,
            name=ar.string("name"),
            position=_enum(ar, "position", AffixPosition),
            kinds=tuple(_equipment_kind(str(k), ar.source) for k in ar.array("kinds")),
            min_level=ar.integer("min_level", 1, minimum=1),
            weight=ar.number("weight", 1.0, minimum=0.0),
            roll=_parse_roll(ar),
        )
    for kind in (ItemKind.WEAPON, ItemKind.ARMOR):
        available = sum(1 for a in affixes.values() if kind in a.kinds)
        most = max(rd.affixes[1] for rd in rarities.values())
        if available < most:
            raise DataError(
                f"{r.source}.affixes",
                f"{kind.value} items can roll {most} affixes but only {available} exist",
            )

    names = r.obj("legendary_names")
    first = tuple(str(n) for n in names.array("first"))
    second = tuple(str(n) for n in names.array("second"))
    if not first or not second:
        raise DataError(names.source, "legendary name lists must not be empty")
    return ItemGenTables(rarities, bases, affixes, first, second)


def _parse_shop(shop_id: str, r: JsonReader) -> ShopDef:
    return ShopDef(
        id=shop_id,
        name=r.string("name"),
        stock=tuple(str(i) for i in r.array("stock", [])),
        random_items=r.integer("random_items", 0, minimum=0),
        luck=r.number("luck", 0.0, minimum=0.0),
        buy_markup=r.number("buy_markup", 1.0, minimum=0.0),
        sell_rate=_fraction(r, "sell_rate", 0.4),
        reroll_cost=r.integer("reroll_cost", 0, minimum=0),
    )


def _parse_tile(symbol: str, r: JsonReader) -> TileDef:
    if len(symbol) != 1:
        raise DataError(r.source, "tile symbols must be a single character")
    return TileDef(
        symbol,
        r.string("name"),
        r.color("color"),
        r.boolean("solid", False),
        r.string("style", "flat"),
    )


def _parse_placements(r: JsonReader, key: str) -> tuple[Placement, ...]:
    placements = []
    for i, raw in enumerate(r.array(key, [])):
        p = JsonReader(raw, f"{r.source}.{key}[{i}]")
        col, row = p.coord("at")
        placements.append(Placement(p.string("id"), col, row))
    return tuple(placements)


def _parse_map(map_id: str, r: JsonReader, tiles: dict[str, TileDef]) -> MapDef:
    rows = tuple(str(row) for row in r.array("tiles"))
    if not rows or any(len(row) != len(rows[0]) for row in rows):
        raise DataError(r.source, "map rows must be non-empty and all the same length")
    for y, row in enumerate(rows):
        for x, symbol in enumerate(row):
            if symbol not in tiles:
                raise DataError(r.source, f"unknown tile '{symbol}' at ({x}, {y})")
    game_map = MapDef(
        id=map_id,
        name=r.string("name"),
        rows=rows,
        player_start=r.coord("player_start"),
        enemies=_parse_placements(r, "enemies"),
        npcs=_parse_placements(r, "npcs"),
    )
    player = Placement("player", *game_map.player_start)
    for p in (player, *game_map.enemies, *game_map.npcs):
        if not (0 <= p.col < game_map.width and 0 <= p.row < game_map.height):
            raise DataError(r.source, f"'{p.def_id}' placed outside the map at ({p.col}, {p.row})")
        if tiles[rows[p.row][p.col]].solid:
            raise DataError(r.source, f"'{p.def_id}' placed on a solid tile at ({p.col}, {p.row})")
    return game_map


# --- cross-reference checks ---------------------------------------------------


def _check_refs(data: GameData) -> None:
    def need(ids: dict[str, Any], ref: str, where: str, what: str) -> None:
        if ref not in ids:
            raise DataError(where, f"unknown {what} '{ref}'")

    if data.config.starting_map not in data.maps:
        raise DataError("config.json", f"unknown starting_map '{data.config.starting_map}'")
    for c in data.classes.values():
        for stack in c.starting_items:
            need(data.items, stack.item_id, f"classes.json.{c.id}", "item")
        for item_id in c.starting_equipment:
            need(data.items, item_id, f"classes.json.{c.id}", "item")
            if data.items[item_id].slot is None:
                raise DataError(f"classes.json.{c.id}", f"'{item_id}' is not equippable")
    for e in data.enemies.values():
        for loot in e.loot:
            need(data.items, loot.item_id, f"enemies.json.{e.id}", "item")
    for n in data.npcs.values():
        need(data.dialogues, n.dialogue_id, f"npcs.json.{n.id}", "dialogue")
    for d in data.dialogues.values():
        for node in d.nodes.values():
            where = f"dialogue.json.{d.id}.nodes.{node.id}"
            for choice in node.choices:
                if choice.give_item:
                    need(data.items, choice.give_item.item_id, where, "item")
                for quest_id in (choice.start_quest, choice.complete_quest):
                    if quest_id is not None:
                        need(data.quests, quest_id, where, "quest")
                if choice.if_quest:
                    need(data.quests, choice.if_quest.quest_id, where, "quest")
                if choice.open_shop is not None:
                    need(data.shops, choice.open_shop, where, "shop")
    for shop in data.shops.values():
        for item_id in shop.stock:
            need(data.items, item_id, f"shops.json.{shop.id}", "item")
    _check_quests(data)
    for m in data.maps.values():
        for p in m.enemies:
            need(data.enemies, p.def_id, f"maps.json.{m.id}", "enemy")
        for p in m.npcs:
            need(data.npcs, p.def_id, f"maps.json.{m.id}", "npc")


def _check_quests(data: GameData) -> None:
    placed: dict[str, int] = {}
    for m in data.maps.values():
        for p in m.enemies:
            placed[p.def_id] = placed.get(p.def_id, 0) + 1
    for q in data.quests.values():
        where = f"quests.json.{q.id}"
        if q.giver not in data.npcs:
            raise DataError(where, f"unknown giver npc '{q.giver}'")
        for stack in q.rewards.items:
            if stack.item_id not in data.items:
                raise DataError(where, f"unknown reward item '{stack.item_id}'")
        for o in q.objectives:
            if o.kind is ObjectiveKind.COLLECT and o.target not in data.items:
                raise DataError(where, f"unknown item '{o.target}'")
            if o.kind is ObjectiveKind.KILL:
                if o.target not in data.enemies:
                    raise DataError(where, f"unknown enemy '{o.target}'")
                # Enemies don't respawn, so asking for more than exist would be impossible.
                if o.count > placed.get(o.target, 0):
                    raise DataError(
                        where,
                        f"asks for {o.count} '{o.target}' but only "
                        f"{placed.get(o.target, 0)} are placed on the maps",
                    )


# --- public API --------------------------------------------------------------


def _read_json(directory: Path | None, name: str) -> JsonReader:
    try:
        if directory is None:
            text = resources.files("rpg.data").joinpath(name).read_text(encoding="utf-8")
        else:
            text = (directory / name).read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise DataError(name, "file not found") from exc
    try:
        return JsonReader(json.loads(text), name)
    except json.JSONDecodeError as exc:
        raise DataError(name, f"invalid JSON (line {exc.lineno}): {exc.msg}") from exc


def load_game_data(directory: Path | None = None) -> GameData:
    """Load and validate all game content.

    Args:
        directory: Folder containing the JSON files. Defaults to the files
            bundled with the ``rpg.data`` package.

    Returns:
        The fully validated content.

    Raises:
        DataError: If any file is missing, malformed or references unknown ids.
    """
    tiles = {s: _parse_tile(s, r) for s, r in _read_json(directory, "tiles.json").items()}
    data = GameData(
        config=_parse_config(_read_json(directory, "config.json")),
        items={k: _parse_item(k, r) for k, r in _read_json(directory, "items.json").items()},
        classes={k: _parse_class(k, r) for k, r in _read_json(directory, "classes.json").items()},
        enemies={k: _parse_enemy(k, r) for k, r in _read_json(directory, "enemies.json").items()},
        npcs={k: _parse_npc(k, r) for k, r in _read_json(directory, "npcs.json").items()},
        dialogues={
            k: _parse_dialogue(k, r) for k, r in _read_json(directory, "dialogue.json").items()
        },
        tiles=tiles,
        maps={k: _parse_map(k, r, tiles) for k, r in _read_json(directory, "maps.json").items()},
        quests={k: _parse_quest(k, r) for k, r in _read_json(directory, "quests.json").items()},
        itemgen=_parse_itemgen(_read_json(directory, "itemgen.json")),
        shops={k: _parse_shop(k, r) for k, r in _read_json(directory, "shops.json").items()},
    )
    if not data.classes:
        raise DataError("classes.json", "at least one class is required")
    _check_refs(data)
    return data
