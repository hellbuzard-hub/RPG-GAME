import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pytest

from rpg.core.geometry import Vec2
from rpg.data.loader import GameData
from rpg.ui.art.tiles import ART_TILE, KNOWN_STYLES, WATER_FRAMES, TilePainter
from rpg.ui.camera import Camera
from rpg.ui.effects import FloatingText, Particle, ParticleSystem, ScreenShake, Slash, advance
from rpg.world.tilemap import TileMap


class TestParticles:
    def test_burst_and_expiry(self) -> None:
        system = ParticleSystem(random.Random(0))
        system.burst(Vec2(), (255, 0, 0), 10, life=(0.2, 0.2))
        assert len(system.particles) == 10
        system.update(0.1)
        assert len(system.particles) == 10
        system.update(0.15)
        assert system.particles == []

    def test_gravity_and_drag(self) -> None:
        system = ParticleSystem()
        system.emit(Particle(Vec2(), Vec2(100, 0), life=1, color=(0, 0, 0), gravity=100, drag=1))
        system.update(0.1)
        p = system.particles[0]
        assert p.velocity.x == pytest.approx(90)
        assert p.velocity.y == pytest.approx(10)

    def test_limit_drops_oldest(self) -> None:
        system = ParticleSystem(limit=3)
        for i in range(5):
            system.emit(Particle(Vec2(i, 0), Vec2(), life=1, color=(0, 0, 0)))
        assert [p.position.x for p in system.particles] == [2, 3, 4]


def test_screen_shake_decays() -> None:
    shake = ScreenShake(max_offset=4, decay=2)
    shake.add(0.8)
    shake.add(0.8)
    assert shake.trauma == 1.0
    assert max(abs(v) for v in shake.offset(random.Random(1))) <= 4
    shake.update(1.0)
    assert shake.trauma == 0.0
    assert shake.offset(random.Random(1)) == (0, 0)


def test_advance_removes_finished_effects() -> None:
    effects = [
        Slash(Vec2(), Vec2(1, 0), 10, duration=0.1),
        Slash(Vec2(), Vec2(1, 0), 10, duration=1),
    ]
    advance(effects, 0.2)
    assert len(effects) == 1
    texts = [FloatingText("1", Vec2(), (0, 0, 0), lifetime=0.1)]
    advance(texts, 0.2)
    assert texts == []


def test_camera_smooth_follow_converges() -> None:
    camera = Camera(100, 100, 1000, 1000)
    camera.follow_smooth(Vec2(500, 500), dt=1 / 60)
    assert 0 < camera.offset.x < 450
    for _ in range(300):
        camera.follow_smooth(Vec2(500, 500), dt=1 / 60)
    assert camera.offset.x == pytest.approx(450, abs=0.01)


class TestTilePainter:
    def test_every_tile_style_has_a_painter(self, game_data: GameData) -> None:
        assert {t.style for t in game_data.tiles.values()} <= KNOWN_STYLES

    def test_layers(self, game_data: GameData) -> None:
        map_def = game_data.maps[game_data.config.starting_map]
        tilemap = TileMap(map_def, game_data.tiles, game_data.config.tile_size)
        painter = TilePainter(tilemap)
        size = (map_def.width * ART_TILE, map_def.height * ART_TILE)
        assert painter.ground().get_size() == size
        assert len(painter.water_frames()) == WATER_FRAMES
        tree_count = sum(row.count("T") for row in map_def.rows)
        assert len(painter.trees()) == tree_count

    def test_painting_is_deterministic(self, game_data: GameData) -> None:
        map_def = game_data.maps[game_data.config.starting_map]
        tilemap = TileMap(map_def, game_data.tiles, game_data.config.tile_size)
        a, b = TilePainter(tilemap).ground(), TilePainter(tilemap).ground()
        assert all(a.get_at((x, 40)) == b.get_at((x, 40)) for x in range(0, 640, 7))
