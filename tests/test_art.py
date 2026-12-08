import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from rpg.data.definitions import Rarity
from rpg.data.loader import GameData
from rpg.ui.art.pixelart import mix, parse, shade, silhouette
from rpg.ui.art.sprites import WALK_FRAMES, Facing, SpriteBank


@pytest.fixture(scope="module")
def bank() -> SpriteBank:
    return SpriteBank()


class TestParse:
    def test_pixels_and_transparency(self) -> None:
        surface = parse(["a.", ".a"], {"a": (255, 0, 0)})
        assert surface.get_size() == (2, 2)
        assert tuple(surface.get_at((0, 0))) == (255, 0, 0, 255)
        assert surface.get_at((1, 0)).a == 0

    def test_ragged_rows_rejected(self) -> None:
        with pytest.raises(ValueError, match="Row 1"):
            parse(["aa", "a"], {"a": (0, 0, 0)})

    def test_unknown_character_rejected(self) -> None:
        with pytest.raises(ValueError, match="'z'"):
            parse(["az"], {"a": (0, 0, 0)})


def test_colour_helpers() -> None:
    assert shade((100, 200, 250), 1.2) == (120, 240, 255)
    assert mix((0, 0, 0), (100, 200, 50), 0.5) == (50, 100, 25)


def test_silhouette_keeps_transparency() -> None:
    surface = parse(["a."], {"a": (10, 20, 30)})
    white = silhouette(surface, (255, 255, 255))
    assert tuple(white.get_at((0, 0))) == (255, 255, 255, 255)
    assert white.get_at((1, 0)).a == 0


def test_facing_from_vector() -> None:
    assert Facing.from_vector(1, 0.2) is Facing.RIGHT
    assert Facing.from_vector(-1, 0) is Facing.LEFT
    assert Facing.from_vector(0, -1) is Facing.UP
    assert Facing.from_vector(0, 0) is Facing.DOWN


def test_every_character_frame_builds(bank: SpriteBank) -> None:
    keys = [*bank.art.humanoids, *bank.art.beasts]
    for key in keys:
        for facing in Facing:
            for frame in range(WALK_FRAMES):
                assert bank.character(key, facing, frame).get_size() == (16, 16)


def test_left_is_mirror_of_right(bank: SpriteBank) -> None:
    right = bank.character("knight", Facing.RIGHT)
    left = bank.character("knight", Facing.LEFT)
    assert tuple(left.get_at((3, 6))) == tuple(right.get_at((12, 6)))


def test_all_game_content_has_art(game_data: GameData, bank: SpriteBank) -> None:
    ids = [*game_data.classes, *game_data.enemies, *game_data.npcs]
    assert [i for i in ids if not bank.has_character(i)] == []
    assert [i for i in game_data.items if not bank.has_icon(i)] == []
    for item_id in game_data.items:
        assert bank.icon(item_id).get_size() == (16, 16)


def test_generated_item_bases_have_icons(game_data: GameData, bank: SpriteBank) -> None:
    for base in game_data.itemgen.bases.values():
        assert bank.has_icon(base.icon), base.id
        for rarity in Rarity:
            assert bank.icon(base.icon, rarity).get_size() == (16, 16)


def test_rarity_tints_generated_icons(bank: SpriteBank) -> None:
    common = bank.icon("gen_sword", Rarity.COMMON)
    epic = bank.icon("gen_sword", Rarity.EPIC)
    assert common.get_at((10, 5)) != epic.get_at((10, 5))  # the blade changes colour
    assert common.get_at((2, 13)) == epic.get_at((2, 13))  # the handle doesn't


def test_flash_is_cached(bank: SpriteBank) -> None:
    assert bank.flash("slime", Facing.DOWN) is bank.flash("slime", Facing.DOWN)
    assert isinstance(bank.flash("slime", Facing.DOWN), pygame.Surface)


def test_outlined_glyph_gets_border() -> None:
    from rpg.ui.art.markers import outlined

    assert outlined(["y"]) == ["ooo", "oyo", "ooo"]
    assert outlined(["y.y"]) == ["ooooo", "oyoyo", "ooooo"]


def test_markers_build() -> None:
    from rpg.ui.art import markers

    assert markers.quest_marker(ready=True).get_size() == (7, 10)
    assert markers.quest_marker(ready=False).get_size() == (5, 10)
    assert markers.coin().get_size() == (9, 9)
