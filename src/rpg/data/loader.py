"""Load and validate game content from JSON.

Every field is type-checked, and cross-references (e.g. an enemy's loot
pointing at an item id) are checked once all files are loaded. Problems
raise :class:`~rpg.core.errors.DataError` naming the file and field, so
content mistakes are caught at startup rather than mid-game.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any, TypeVar

from rpg.core.errors import DataError
from rpg.data.definitions import (
    ClassDef,
    Color,
    DialogueChoice,
    DialogueNode,
    DialogueTree,
    EnemyDef,
    GameConfig,
    ItemDef,
    ItemKind,
    ItemStack,
    LootEntry,
    MapDef,
    NpcDef,
    Placement,
    TileDef,
)
from rpg.entities.stats import Stats, XpCurve

T = TypeVar("T")


class _Reader:
    """Typed accessor over a JSON object that reports errors with their location."""

    def __init__(self, data: Any, source: str) -> None:
        if not isinstance(data, dict):
            raise DataError(source, f"expected an object, got {type(data).__name__}")
        self._data: dict[str, Any] = data
        self.source = source

    def _get(self, key: str, kind: type[T] | tuple[type, ...], default: Any = ...) -> Any:
        if key not in self._data:
            if default is ...:
                raise DataError(self.source, f"missing required field '{key}'")
            return default
        value = self._data[key]
        # bool is a subclass of int; reject it where a number is expected.
        if isinstance(value, bool) and bool not in (kind if isinstance(kind, tuple) else (kind,)):
            raise DataError(self.source, f"field '{key}' must not be a boolean")
        if not isinstance(value, kind):
            raise DataError(self.source, f"field '{key}' has the wrong type")
        return value

    def string(self, key: str, default: str | None = None) -> str:
        """Read a string field."""
        return str(self._get(key, str, ... if default is None else default))

    def opt_str(self, key: str) -> str | None:
        """Read an optional string field."""
        value = self._get(key, str, None)
        return None if value is None else str(value)

    def integer(self, key: str, default: int | None = None, minimum: int | None = None) -> int:
        """Read an integer field, optionally enforcing a minimum."""
        value = int(self._get(key, int, ... if default is None else default))
        if minimum is not None and value < minimum:
            raise DataError(self.source, f"field '{key}' must be >= {minimum}")
        return value

    def number(self, key: str, default: float | None = None, minimum: float | None = None) -> float:
        """Read a numeric field as a float, optionally enforcing a minimum."""
        value = float(self._get(key, (int, float), ... if default is None else default))
        if minimum is not None and value < minimum:
            raise DataError(self.source, f"field '{key}' must be >= {minimum}")
        return value

    def boolean(self, key: str, default: bool | None = None) -> bool:
        """Read a boolean field."""
        return bool(self._get(key, bool, ... if default is None else default))

    def array(self, key: str, default: list[Any] | None = None) -> list[Any]:
        """Read a list field."""
        return list(self._get(key, list, ... if default is None else default))

    def obj(self, key: str, default: dict[str, Any] | None = None) -> _Reader:
        """Read a nested object field."""
        value = self._get(key, dict, ... if default is None else default)
        return _Reader(value, f"{self.source}.{key}")

    def items(self) -> Iterator[tuple[str, _Reader]]:
        """Iterate over (key, nested object) pairs."""
        for key, value in self._data.items():
            yield key, _Reader(value, f"{self.source}.{key}")

    def has(self, key: str) -> bool:
        """Return True if the object contains ``key``."""
        return key in self._data

    def color(self, key: str) -> Color:
        """Read an ``[r, g, b]`` colour with components in 0-255."""
        raw = self.array(key)
        if len(raw) != 3 or not all(isinstance(c, int) and 0 <= c <= 255 for c in raw):
            raise DataError(self.source, f"field '{key}' must be [r, g, b] with values 0-255")
        return (raw[0], raw[1], raw[2])

    def coord(self, key: str) -> tuple[int, int]:
        """Read a ``[col, row]`` tile coordinate."""
        raw = self.array(key)
        if len(raw) != 2 or not all(isinstance(c, int) and not isinstance(c, bool) for c in raw):
            raise DataError(self.source, f"field '{key}' must be [col, row] integers")
        return (raw[0], raw[1])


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


# --- individual parsers ------------------------------------------------------


def _parse_stats(r: _Reader, *, allow_negative: bool = False) -> Stats:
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
    r = _Reader(raw, source)
    return ItemStack(r.string("item"), r.integer("quantity", 1, minimum=1))


def _parse_config(r: _Reader) -> GameConfig:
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


def _parse_item(item_id: str, r: _Reader) -> ItemDef:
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
        bonus=_parse_stats(r.obj("bonus", {}), allow_negative=True),
    )


def _parse_class(class_id: str, r: _Reader) -> ClassDef:
    return ClassDef(
        id=class_id,
        name=r.string("name"),
        description=r.string("description", ""),
        base_stats=_parse_stats(r.obj("base_stats")),
        growth=_parse_stats(r.obj("growth")),
        color=r.color("color"),
        starting_items=tuple(
            _parse_stack(s, f"{r.source}.starting_items[{i}]")
            for i, s in enumerate(r.array("starting_items", []))
        ),
        starting_equipment=tuple(str(e) for e in r.array("starting_equipment", [])),
    )


def _parse_loot(raw: Any, source: str) -> LootEntry:
    r = _Reader(raw, source)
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


def _parse_enemy(enemy_id: str, r: _Reader) -> EnemyDef:
    return EnemyDef(
        id=enemy_id,
        name=r.string("name"),
        stats=_parse_stats(r.obj("stats")),
        xp_reward=r.integer("xp_reward", minimum=0),
        size=r.integer("size", minimum=1),
        color=r.color("color"),
        aggro_radius=r.number("aggro_radius", minimum=0.0),
        attack_range=r.number("attack_range", minimum=1.0),
        attack_cooldown=r.number("attack_cooldown", minimum=0.0),
        loot=tuple(
            _parse_loot(raw, f"{r.source}.loot[{i}]") for i, raw in enumerate(r.array("loot", []))
        ),
    )


def _parse_npc(npc_id: str, r: _Reader) -> NpcDef:
    return NpcDef(npc_id, r.string("name"), r.string("dialogue"), r.color("color"))


def _parse_choice(raw: Any, source: str) -> DialogueChoice:
    r = _Reader(raw, source)
    give = _parse_stack(raw["give_item"], f"{source}.give_item") if r.has("give_item") else None
    return DialogueChoice(
        text=r.string("text"),
        next_node=r.opt_str("next"),
        give_item=give,
        set_flag=r.opt_str("set_flag"),
        hide_if_flag=r.opt_str("hide_if_flag"),
    )


def _parse_dialogue(dialogue_id: str, r: _Reader) -> DialogueTree:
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


def _parse_tile(symbol: str, r: _Reader) -> TileDef:
    if len(symbol) != 1:
        raise DataError(r.source, "tile symbols must be a single character")
    return TileDef(symbol, r.string("name"), r.color("color"), r.boolean("solid", False))


def _parse_placements(r: _Reader, key: str) -> tuple[Placement, ...]:
    placements = []
    for i, raw in enumerate(r.array(key, [])):
        p = _Reader(raw, f"{r.source}.{key}[{i}]")
        col, row = p.coord("at")
        placements.append(Placement(p.string("id"), col, row))
    return tuple(placements)


def _parse_map(map_id: str, r: _Reader, tiles: dict[str, TileDef]) -> MapDef:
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
            for choice in node.choices:
                if choice.give_item:
                    need(data.items, choice.give_item.item_id, f"dialogue.json.{d.id}", "item")
    for m in data.maps.values():
        for p in m.enemies:
            need(data.enemies, p.def_id, f"maps.json.{m.id}", "enemy")
        for p in m.npcs:
            need(data.npcs, p.def_id, f"maps.json.{m.id}", "npc")


# --- public API --------------------------------------------------------------


def _read_json(directory: Path | None, name: str) -> _Reader:
    try:
        if directory is None:
            text = resources.files("rpg.data").joinpath(name).read_text(encoding="utf-8")
        else:
            text = (directory / name).read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise DataError(name, "file not found") from exc
    try:
        return _Reader(json.loads(text), name)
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
    )
    if not data.classes:
        raise DataError("classes.json", "at least one class is required")
    _check_refs(data)
    return data
