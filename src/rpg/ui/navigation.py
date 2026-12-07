"""Transitions between top-level screens.

Scenes link to each other in a cycle (title -> game -> game over -> title),
so the scene classes are imported inside these functions. Keeping every
such import in this one module avoids circular imports between scene files.
"""

from __future__ import annotations

from rpg.core.errors import SaveError
from rpg.ui import session
from rpg.ui.context import AppContext
from rpg.world.world import World


def show_title(ctx: AppContext) -> None:
    """Go to the title screen."""
    from rpg.ui.scenes.title import TitleScene

    ctx.scenes.replace(TitleScene(ctx))


def show_class_select(ctx: AppContext) -> None:
    """Go to the class selection screen."""
    from rpg.ui.scenes.class_select import ClassSelectScene

    ctx.scenes.replace(ClassSelectScene(ctx))


def play(ctx: AppContext, world: World) -> None:
    """Start gameplay in ``world``."""
    from rpg.ui.scenes.gameplay import GameplayScene

    ctx.scenes.replace(GameplayScene(ctx, world))


def continue_saved_game(ctx: AppContext) -> str | None:
    """Load the save and start playing it. Returns an error message on failure."""
    try:
        world = session.load_world(ctx)
    except SaveError as exc:
        return str(exc)
    play(ctx, world)
    return None
