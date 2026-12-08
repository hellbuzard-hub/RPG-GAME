"""Versioned JSON save files.

Saves are written atomically (to a temporary file, then renamed over the old
one), so a crash mid-save can never corrupt an existing save. Loading checks
every field and every id against the current game data and raises
:class:`~rpg.core.errors.SaveError` rather than starting a broken game.
"""

from __future__ import annotations

import json
import os
import random
import tempfile
from pathlib import Path
from typing import Any

from rpg.core.errors import DataError, InventoryError, QuestError, SaveError
from rpg.core.events import EventBus
from rpg.core.geometry import Vec2
from rpg.data.definitions import EquipSlot
from rpg.data.loader import GameData
from rpg.data.reader import JsonReader
from rpg.entities.player import Player
from rpg.entities.stats import Progression
from rpg.systems.quests import QuestProgress
from rpg.world.world import World

SAVE_VERSION = 2
"""Version 2 added quest progress. Version 1 saves still load, with no quests started."""
SUPPORTED_VERSIONS = frozenset({1, 2})
SAVE_DIR_ENV = "EMBERFALL_SAVE_DIR"


def default_save_path() -> Path:
    """Where the game saves: ``$EMBERFALL_SAVE_DIR/save.json`` or ``~/.emberfall/save.json``."""
    base = os.environ.get(SAVE_DIR_ENV)
    return (Path(base) if base else Path.home() / ".emberfall") / "save.json"


def snapshot(world: World) -> dict[str, Any]:
    """Serialise the persistent parts of the game to a JSON-compatible dict."""
    player = world.player
    return {
        "version": SAVE_VERSION,
        "map_id": world.map_id,
        "player": {
            "class_id": player.class_def.id,
            "position": [player.position.x, player.position.y],
            "hp": player.hp,
            "level": player.progression.level,
            "xp": player.progression.xp,
            "gold": player.gold,
            "inventory": [
                {"item": s.item.id, "quantity": s.quantity} for s in player.inventory.slots
            ],
            "equipment": {slot.value: item.id for slot, item in player.equipment.items().items()},
        },
        "flags": sorted(world.flags),
        "defeated": sorted(world.defeated),
        "quests": _quests_to_json(world.quests.snapshot()),
    }


def _quests_to_json(progress: QuestProgress) -> dict[str, Any]:
    return {"started": progress.started, "completed": progress.completed, "kills": progress.kills}


def _quests_from_json(q: JsonReader) -> QuestProgress:
    kills = q.obj("kills", {})
    return QuestProgress(
        started=[str(i) for i in q.array("started", [])],
        completed=[str(i) for i in q.array("completed", [])],
        kills={enemy_id: kills.integer(enemy_id, minimum=0) for enemy_id in kills.fields()},
    )


def save_game(world: World, path: Path) -> None:
    """Write the game to ``path`` atomically.

    Raises:
        SaveError: If the file cannot be written.
    """
    payload = json.dumps(snapshot(world), indent=2)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".save-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(tmp_name, path)
        except BaseException:
            Path(tmp_name).unlink(missing_ok=True)
            raise
    except OSError as exc:
        raise SaveError(f"Could not write save to {path}: {exc}") from exc


def load_game(path: Path, data: GameData, rng: random.Random, bus: EventBus) -> World:
    """Rebuild a :class:`World` from a save file.

    Raises:
        SaveError: If the file is missing, unreadable, from an unsupported
            version, or references content that no longer exists.
    """
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SaveError(f"No save file at {path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise SaveError(f"Save file is unreadable: {exc}") from exc
    try:
        return _restore(JsonReader(raw, "save"), data, rng, bus)
    except (DataError, InventoryError, QuestError, KeyError, TypeError, ValueError) as exc:
        raise SaveError(f"Save file is invalid: {exc}") from exc


def _restore(save: JsonReader, data: GameData, rng: random.Random, bus: EventBus) -> World:
    version = save.integer("version")
    if version not in SUPPORTED_VERSIONS:
        raise SaveError(f"Unsupported save version {version} (expected {SAVE_VERSION})")
    map_id = save.string("map_id")
    if map_id not in data.maps:
        raise SaveError(f"Unknown map '{map_id}'")

    p = save.obj("player")
    class_id = p.string("class_id")
    if class_id not in data.classes:
        raise SaveError(f"Unknown class '{class_id}'")
    x, y = (float(v) for v in p.array("position"))
    player = Player.create(data.classes[class_id], data, Vec2(x, y))
    player.progression = Progression(
        data.config.xp_curve,
        level=min(p.integer("level", minimum=1), data.config.xp_curve.max_level),
        xp=p.integer("xp", minimum=0),
    )
    player.gold = p.integer("gold", 0, minimum=0)

    player.inventory.clear()
    for i, raw in enumerate(p.array("inventory")):
        entry = JsonReader(raw, f"save.player.inventory[{i}]")
        leftover = player.inventory.add(entry.string("item"), entry.integer("quantity", minimum=1))
        if leftover:
            raise SaveError("Saved inventory does not fit in the current inventory size")

    equipment = p.obj("equipment")
    for slot in EquipSlot:
        player.equipment.unequip(slot)
    for slot in EquipSlot:
        item_id = equipment.opt_string(slot.value)
        if item_id is None:
            continue
        item = data.items.get(item_id)
        if item is None or item.slot is not slot:
            raise SaveError(f"'{item_id}' cannot be equipped as {slot.value}")
        player.equipment.equip(item)

    player.hp = p.integer("hp", minimum=1)
    player.clamp_hp()

    flags = {str(f) for f in save.array("flags", [])}
    defeated = {int(i) for i in save.array("defeated", [])}
    quests = _quests_from_json(save.obj("quests", {}))
    for quest_id in (*quests.started, *quests.completed):
        if quest_id not in data.quests:
            raise SaveError(f"Unknown quest '{quest_id}'")
    world = World(data, player, map_id, rng, bus, flags=flags, defeated=defeated, quests=quests)
    if world.tilemap.collides(player.hitbox):
        # The map changed since this save was made; don't leave the player in a wall.
        world.place_player_at_start()
    return world
