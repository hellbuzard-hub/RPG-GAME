"""Starting, saving and loading games from the UI."""

from __future__ import annotations

from rpg.core.events import EventBus
from rpg.core.geometry import Vec2
from rpg.entities.player import Player
from rpg.systems.save_load import load_game, save_game
from rpg.ui.context import AppContext
from rpg.world.world import World


def new_world(ctx: AppContext, class_id: str) -> World:
    """Create a fresh game with a level-1 hero of ``class_id``."""
    data = ctx.data
    player = Player.create(data.classes[class_id], data, Vec2())
    world = World(data, player, data.config.starting_map, ctx.rng, EventBus())
    world.place_player_at_start()
    return world


def has_save(ctx: AppContext) -> bool:
    """True if a save file exists."""
    return ctx.save_path.is_file()


def load_world(ctx: AppContext) -> World:
    """Load the saved game. Raises :class:`~rpg.core.errors.SaveError` on failure."""
    return load_game(ctx.save_path, ctx.data, ctx.rng, EventBus())


def save_world(ctx: AppContext, world: World) -> None:
    """Save the game. Raises :class:`~rpg.core.errors.SaveError` on failure."""
    save_game(world, ctx.save_path)
