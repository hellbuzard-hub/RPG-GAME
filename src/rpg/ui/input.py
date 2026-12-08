"""Keyboard bindings and translation of key state into :class:`InputState`."""

from __future__ import annotations

from collections.abc import Sequence

import pygame

from rpg.core.geometry import Vec2
from rpg.core.input import InputState

MOVE_UP = (pygame.K_w, pygame.K_UP)
MOVE_DOWN = (pygame.K_s, pygame.K_DOWN)
MOVE_LEFT = (pygame.K_a, pygame.K_LEFT)
MOVE_RIGHT = (pygame.K_d, pygame.K_RIGHT)
ATTACK = (pygame.K_SPACE, pygame.K_j)
INTERACT = (pygame.K_e,)
INVENTORY = (pygame.K_i, pygame.K_TAB)
JOURNAL = (pygame.K_l,)
QUICK_POTION = (pygame.K_1, pygame.K_q)
PAUSE = (pygame.K_ESCAPE,)
QUICK_SAVE = (pygame.K_F5,)
QUICK_LOAD = (pygame.K_F9,)


def _any(pressed: Sequence[bool], keys: tuple[int, ...]) -> bool:
    return any(pressed[k] for k in keys)


def read_input(pressed: Sequence[bool], attack_pressed: bool) -> InputState:
    """Build the step's input from held keys plus any attack press since the last step."""
    move = Vec2(
        float(_any(pressed, MOVE_RIGHT)) - float(_any(pressed, MOVE_LEFT)),
        float(_any(pressed, MOVE_DOWN)) - float(_any(pressed, MOVE_UP)),
    )
    return InputState(move=move, attack=attack_pressed or _any(pressed, ATTACK))
