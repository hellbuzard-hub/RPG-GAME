"""Device-independent player intent for one simulation step."""

from __future__ import annotations

from dataclasses import dataclass, field

from rpg.core.geometry import Vec2


@dataclass(frozen=True, slots=True)
class InputState:
    """What the player wants to do this step, decoupled from keyboards and gamepads.

    Attributes:
        move: Desired movement direction; any length, normalised by the simulation.
        attack: True on the step the attack button was pressed.
    """

    move: Vec2 = field(default_factory=Vec2)
    attack: bool = False
