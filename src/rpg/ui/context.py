"""State shared by every scene."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

from rpg.data.loader import GameData
from rpg.ui.art.sprites import SpriteBank
from rpg.ui.scene import SceneManager
from rpg.ui.theme import Fonts


@dataclass
class AppContext:
    """Everything a scene needs that outlives any single scene."""

    data: GameData
    fonts: Fonts
    save_path: Path
    rng: random.Random = field(default_factory=random.Random)
    scenes: SceneManager = field(default_factory=SceneManager)
    sprites: SpriteBank = field(default_factory=SpriteBank)
    running: bool = True
