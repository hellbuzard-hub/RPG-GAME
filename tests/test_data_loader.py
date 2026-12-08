import json
import shutil
from collections.abc import Callable
from importlib import resources
from pathlib import Path
from typing import Any

import pytest

from rpg.core.errors import DataError
from rpg.data.definitions import EquipSlot, ItemKind
from rpg.data.loader import load_game_data

DATA_DIR = Path(str(resources.files("rpg.data")))


@pytest.fixture
def data_copy(tmp_path: Path) -> Path:
    for path in DATA_DIR.glob("*.json"):
        shutil.copy(path, tmp_path)
    return tmp_path


def mutate(directory: Path, name: str, change: Callable[[Any], None]) -> None:
    path = directory / name
    content = json.loads(path.read_text())
    change(content)
    path.write_text(json.dumps(content))


def test_bundled_content_loads() -> None:
    data = load_game_data()
    assert data.config.starting_map in data.maps
    assert data.items["iron_sword"].kind is ItemKind.WEAPON
    assert data.items["iron_sword"].slot is EquipSlot.WEAPON
    assert data.items["health_potion"].slot is None
    assert {"knight", "rogue"} <= data.classes.keys()


def test_missing_file(data_copy: Path) -> None:
    (data_copy / "items.json").unlink()
    with pytest.raises(DataError, match=r"items\.json: file not found"):
        load_game_data(data_copy)


def test_invalid_json_reports_line(data_copy: Path) -> None:
    (data_copy / "npcs.json").write_text("{\n  oops\n}")
    with pytest.raises(DataError, match=r"npcs\.json: invalid JSON \(line 2\)"):
        load_game_data(data_copy)


def test_missing_required_field(data_copy: Path) -> None:
    mutate(data_copy, "enemies.json", lambda d: d["slime"].pop("xp_reward"))
    with pytest.raises(
        DataError, match=r"enemies\.json\.slime: missing required field 'xp_reward'"
    ):
        load_game_data(data_copy)


def test_wrong_type(data_copy: Path) -> None:
    mutate(data_copy, "items.json", lambda d: d["health_potion"].update(heal="lots"))
    with pytest.raises(DataError, match="'heal' has the wrong type"):
        load_game_data(data_copy)


def test_boolean_rejected_as_number(data_copy: Path) -> None:
    mutate(data_copy, "items.json", lambda d: d["health_potion"].update(heal=True))
    with pytest.raises(DataError, match="must not be a boolean"):
        load_game_data(data_copy)


def test_negative_value_rejected(data_copy: Path) -> None:
    mutate(data_copy, "items.json", lambda d: d["health_potion"].update(max_stack=0))
    with pytest.raises(DataError, match="'max_stack' must be >= 1"):
        load_game_data(data_copy)


def test_unknown_item_kind(data_copy: Path) -> None:
    mutate(data_copy, "items.json", lambda d: d["slime_gel"].update(kind="food"))
    with pytest.raises(DataError, match="unknown item kind 'food'"):
        load_game_data(data_copy)


def test_unknown_loot_reference(data_copy: Path) -> None:
    mutate(
        data_copy,
        "enemies.json",
        lambda d: d["slime"]["loot"].append({"item": "ghost", "chance": 1}),
    )
    with pytest.raises(DataError, match="unknown item 'ghost'"):
        load_game_data(data_copy)


def test_loot_chance_out_of_range(data_copy: Path) -> None:
    mutate(data_copy, "enemies.json", lambda d: d["slime"]["loot"][0].update(chance=1.5))
    with pytest.raises(DataError, match="between 0 and 1"):
        load_game_data(data_copy)


def test_dialogue_dangling_next(data_copy: Path) -> None:
    mutate(
        data_copy,
        "dialogue.json",
        lambda d: d["guard_warning"]["nodes"]["warn"]["choices"][0].update(next="nowhere"),
    )
    with pytest.raises(DataError, match="unknown node 'nowhere'"):
        load_game_data(data_copy)


def test_unequippable_starting_equipment(data_copy: Path) -> None:
    mutate(
        data_copy, "classes.json", lambda d: d["knight"].update(starting_equipment=["slime_gel"])
    )
    with pytest.raises(DataError, match="'slime_gel' is not equippable"):
        load_game_data(data_copy)


def test_ragged_map_rows(data_copy: Path) -> None:
    mutate(data_copy, "maps.json", lambda d: d["emberfall_vale"]["tiles"].append("T"))
    with pytest.raises(DataError, match="same length"):
        load_game_data(data_copy)


def test_entity_on_solid_tile(data_copy: Path) -> None:
    mutate(data_copy, "maps.json", lambda d: d["emberfall_vale"].update(player_start=[0, 0]))
    with pytest.raises(DataError, match="solid tile"):
        load_game_data(data_copy)


def test_entity_outside_map(data_copy: Path) -> None:
    mutate(
        data_copy,
        "maps.json",
        lambda d: d["emberfall_vale"]["enemies"].append({"id": "slime", "at": [999, 1]}),
    )
    with pytest.raises(DataError, match="outside the map"):
        load_game_data(data_copy)


def test_knockback_resist_out_of_range(data_copy: Path) -> None:
    mutate(data_copy, "enemies.json", lambda d: d["wolf"].update(knockback_resist=1.5))
    with pytest.raises(DataError, match="'knockback_resist' must be between 0 and 1"):
        load_game_data(data_copy)


def test_bundled_quests_load() -> None:
    data = load_game_data()
    assert {"clear_ruins", "wolf_hunt", "gel_for_ilsa"} <= data.quests.keys()


def test_impossible_kill_quest_rejected(data_copy: Path) -> None:
    mutate(data_copy, "quests.json", lambda d: d["wolf_hunt"]["objectives"][0].update(count=9))
    with pytest.raises(DataError, match="only 3 are placed"):
        load_game_data(data_copy)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda q: q.update(giver="ghost"), "unknown giver npc 'ghost'"),
        (lambda q: q["objectives"][0].update(target="dragon"), "unknown enemy 'dragon'"),
        (lambda q: q["objectives"][0].update(kind="escort"), "must be one of kill, collect"),
        (lambda q: q.update(objectives=[]), "at least one objective"),
        (lambda q: q["rewards"]["items"].append({"item": "ghost"}), "unknown reward item"),
    ],
)
def test_invalid_quest(data_copy: Path, change: Callable[[Any], None], message: str) -> None:
    mutate(data_copy, "quests.json", lambda d: change(d["wolf_hunt"]))
    with pytest.raises(DataError, match=message):
        load_game_data(data_copy)


def test_dialogue_unknown_quest(data_copy: Path) -> None:
    mutate(
        data_copy,
        "dialogue.json",
        lambda d: d["guard_warning"]["nodes"]["warn"]["choices"][0].update(
            if_quest={"quest": "nope", "state": "active"}
        ),
    )
    with pytest.raises(DataError, match="unknown quest 'nope'"):
        load_game_data(data_copy)


def test_dialogue_bad_quest_state(data_copy: Path) -> None:
    mutate(
        data_copy,
        "dialogue.json",
        lambda d: d["guard_warning"]["nodes"]["warn"]["choices"][0]["if_quest"].update(
            state="halfway"
        ),
    )
    with pytest.raises(DataError, match="must be one of available, active, ready, completed"):
        load_game_data(data_copy)


def test_bundled_itemgen_and_shops_load() -> None:
    data = load_game_data()
    assert data.itemgen.bases and data.itemgen.affixes
    assert data.shops["merchant"].random_items > 0
    assert data.enemies["skeleton"].gear is not None


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["bases"]["dagger"].update(kind="potion"), "must be weapon or armor"),
        (lambda d: d["bases"]["dagger"]["stats"][0].update(stat="luck"), "unknown stat 'luck'"),
        (lambda d: d["bases"]["dagger"]["stats"][0].update(range=[5, 1]), "low <= high"),
        (lambda d: d["affixes"]["sharp"].update(position="middle"), "prefix, suffix"),
        (lambda d: d["rarities"].pop("epic"), "missing rarities: epic"),
        (lambda d: d["rarities"]["legendary"].update(affixes=[20, 20]), "only"),
        (lambda d: d["legendary_names"].update(first=[]), "must not be empty"),
    ],
)
def test_invalid_itemgen(data_copy: Path, change: Callable[[Any], None], message: str) -> None:
    mutate(data_copy, "itemgen.json", change)
    with pytest.raises(DataError, match=message):
        load_game_data(data_copy)


def test_shop_unknown_item(data_copy: Path) -> None:
    mutate(data_copy, "shops.json", lambda d: d["merchant"]["stock"].append("ghost"))
    with pytest.raises(DataError, match="unknown item 'ghost'"):
        load_game_data(data_copy)


def test_dialogue_unknown_shop(data_copy: Path) -> None:
    mutate(
        data_copy,
        "dialogue.json",
        lambda d: d["merchant"]["nodes"]["hello"]["choices"][0].update(open_shop="bazaar"),
    )
    with pytest.raises(DataError, match="unknown shop 'bazaar'"):
        load_game_data(data_copy)


def test_bad_enemy_gold_range(data_copy: Path) -> None:
    mutate(data_copy, "enemies.json", lambda d: d["slime"].update(gold=[9, 2]))
    with pytest.raises(DataError, match="min <= max"):
        load_game_data(data_copy)
