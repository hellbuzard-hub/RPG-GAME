"""Character sprites: a shared humanoid template recoloured per character, plus beasts.

Palette keys used by the humanoid template:

    o outline      s skin        S skin shadow   e eyes
    h hair/helmet  H its shadow  c clothing      C clothing shadow
    b belt/trim    l legs        L leg shadow    f feet
    x, y, z        optional extra details (plumes, beards, ears...)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from rpg.ui.art.pixelart import Color

# --- humanoid template (16x16: head rows 0-7, body 8-12, legs 13-15) -------------

HEAD_DOWN = (
    "................",
    ".....oooooo.....",
    "....ohhhhhho....",
    "...ohhhhhhhho...",
    "...ohhsssshho...",
    "...ohsessesho...",
    "...oHssssssHo...",
    "....oSssssSo....",
)
HEAD_UP = (
    "................",
    ".....oooooo.....",
    "....ohhhhhho....",
    "...ohhhhhhhho...",
    "...ohhhhhhhho...",
    "...ohhhhhhhho...",
    "...oHhhhhhhHo...",
    "....oHhhhhHo....",
)
HEAD_SIDE = (
    "................",
    ".....oooooo.....",
    "....ohhhhhho....",
    "...ohhhhhhhho...",
    "...ohhhhsssso...",
    "...ohhhhsseso...",
    "...oHhhhssssso..",
    "....oHhSssSo....",
)
BODY_FRONT = (
    "...occcccccco...",
    "..osccccccccso..",
    "..oSCccccccCSo..",
    "...obbbbbbbbo...",
    "...oCccccccCo...",
)
BODY_SIDE = (
    "....occcccco....",
    "....occsscco....",
    "....oCcsscCo....",
    "....obbbbbbo....",
    "....oCccccCo....",
)
LEGS_FRONT = (
    (  # standing
        "....olLo..oLlo..",
        "....olLo..oLlo..",
        "....offo..offo..",
    ),
    (  # left foot forward
        "....olLo..oLlo..",
        "....offo..oLlo..",
        "..........offo..",
    ),
    (  # right foot forward
        "....olLo..oLlo..",
        "....olLo..offo..",
        "....offo........",
    ),
)
LEGS_SIDE = (
    (
        ".....olLLlo.....",
        ".....olLLlo.....",
        ".....offffo.....",
    ),
    (
        "....olLo.oLlo...",
        "...olLo...oLlo..",
        "...ofo.....ofo..",
    ),
    (
        ".....olLLlo.....",
        "....olLooLlo....",
        "....ofo..ofo....",
    ),
)

Pixel = tuple[int, int, str]
"""An extra detail: (x, y, palette key)."""


@dataclass(frozen=True, slots=True)
class HumanoidStyle:
    """A palette (and optional extra pixels per view) applied to the humanoid template."""

    palette: dict[str, Color]
    extras_front: tuple[Pixel, ...] = ()
    extras_back: tuple[Pixel, ...] = ()
    extras_side: tuple[Pixel, ...] = ()


@dataclass(frozen=True, slots=True)
class BeastStyle:
    """A hand-drawn creature: frames for one horizontal view (mirrored for the other)."""

    frames: tuple[tuple[str, ...], ...]
    palette: dict[str, Color]
    squash: bool = False
    """If True the renderer squashes and stretches the sprite (slimes)."""


OUTLINE: Color = (28, 22, 30)
_BASE: dict[str, Color] = {"o": OUTLINE, "e": (30, 24, 36), "f": (52, 40, 36)}


def _palette(**colors: Color) -> dict[str, Color]:
    return {**_BASE, **colors}


_SKIN = {"s": (238, 196, 160), "S": (204, 150, 120)}
PLUME = ((7, 0, "x"), (8, 0, "x"), (8, 1, "x"), (7, 1, "x"))
PLUME_SIDE = ((5, 0, "x"), (6, 0, "x"), (4, 1, "x"), (5, 1, "x"))
BEARD = (
    (5, 7, "x"),
    (6, 7, "x"),
    (7, 7, "x"),
    (8, 7, "x"),
    (9, 7, "x"),
    (10, 7, "x"),
    (6, 8, "x"),
    (7, 8, "x"),
    (8, 8, "x"),
    (9, 8, "x"),
    (7, 9, "x"),
    (8, 9, "x"),
)
BEARD_SIDE = ((8, 7, "x"), (9, 7, "x"), (10, 7, "x"), (11, 7, "x"), (9, 8, "x"), (10, 8, "x"))
EARS = ((2, 4, "s"), (1, 3, "s"), (13, 4, "s"), (14, 3, "s"))
EARS_SIDE = ((4, 3, "s"), (3, 2, "s"))

HUMANOIDS: dict[str, HumanoidStyle] = {
    # --- playable classes ---
    "knight": HumanoidStyle(
        _palette(
            **_SKIN,
            h=(188, 194, 210),
            H=(118, 124, 146),
            c=(64, 98, 182),
            C=(42, 64, 128),
            b=(222, 182, 74),
            l=(150, 156, 172),
            L=(104, 110, 128),
            x=(206, 52, 52),
        ),
        extras_front=PLUME,
        extras_back=PLUME,
        extras_side=PLUME_SIDE,
    ),
    "rogue": HumanoidStyle(
        _palette(
            **_SKIN,
            h=(54, 104, 68),
            H=(34, 70, 46),
            c=(118, 84, 56),
            C=(82, 56, 38),
            b=(40, 32, 30),
            l=(70, 62, 58),
            L=(48, 42, 40),
        )
    ),
    # --- NPCs ---
    "elder": HumanoidStyle(
        _palette(
            **_SKIN,
            h=(226, 226, 232),
            H=(170, 170, 182),
            c=(124, 78, 160),
            C=(86, 50, 116),
            b=(224, 186, 90),
            l=(124, 78, 160),
            L=(86, 50, 116),
            x=(236, 236, 240),
        ),
        extras_front=BEARD,
        extras_side=BEARD_SIDE,
    ),
    "guard": HumanoidStyle(
        _palette(
            **_SKIN,
            h=(150, 156, 168),
            H=(100, 104, 118),
            c=(176, 52, 46),
            C=(120, 34, 32),
            b=(70, 52, 40),
            l=(84, 70, 60),
            L=(60, 50, 44),
        )
    ),
    "herbalist": HumanoidStyle(
        _palette(
            **_SKIN,
            h=(214, 114, 54),
            H=(160, 78, 38),
            c=(220, 194, 92),
            C=(168, 142, 58),
            b=(90, 140, 70),
            l=(220, 194, 92),
            L=(168, 142, 58),
        )
    ),
    "merchant": HumanoidStyle(
        _palette(
            **_SKIN,
            h=(58, 120, 108),
            H=(38, 84, 76),
            c=(150, 92, 52),
            C=(108, 64, 36),
            b=(226, 186, 76),
            l=(92, 70, 56),
            L=(66, 50, 40),
            x=(120, 76, 50),
        ),
        extras_front=BEARD[6:],
        extras_side=BEARD_SIDE[3:],
    ),
    # --- enemies ---
    "goblin": HumanoidStyle(
        _palette(
            s=(128, 176, 76),
            S=(92, 134, 54),
            e=(250, 220, 60),
            h=(98, 140, 58),
            H=(70, 104, 42),
            c=(124, 94, 60),
            C=(88, 64, 42),
            b=(60, 44, 32),
            l=(88, 64, 42),
            L=(64, 46, 30),
        ),
        extras_front=EARS,
        extras_back=EARS,
        extras_side=EARS_SIDE,
    ),
    "skeleton": HumanoidStyle(
        _palette(
            s=(232, 226, 206),
            S=(180, 172, 152),
            e=(236, 64, 50),
            h=(232, 226, 206),
            H=(180, 172, 152),
            c=(74, 70, 78),
            C=(52, 48, 56),
            b=(140, 120, 90),
            l=(232, 226, 206),
            L=(180, 172, 152),
            f=(180, 172, 152),
        )
    ),
}

BEASTS: dict[str, BeastStyle] = {
    "slime": BeastStyle(
        frames=(
            (
                "................",
                "................",
                "................",
                "................",
                "................",
                "......oooo......",
                "....oohhhhoo....",
                "...ohwwhhhhho...",
                "..ohwwhhhhhhho..",
                "..ohhhhhhhhhho..",
                ".ohhhehhhhehhho.",
                ".ohhhhhhhhhhhho.",
                ".oHhhhhhhhhhhHo.",
                ".oHHhhhhhhhhHHo.",
                "..oHHHHHHHHHHo..",
                "...oooooooooo...",
            ),
        ),
        palette={
            "o": (24, 60, 34),
            "h": (96, 206, 116),
            "H": (58, 150, 80),
            "w": (206, 250, 210),
            "e": (20, 40, 26),
        },
        squash=True,
    ),
    "wolf": BeastStyle(
        frames=(
            (
                "................",
                "................",
                "................",
                "..........o..o..",
                ".........ohooho.",
                "........ohhhhho.",
                ".o.....ohhhehhho",
                "oho..ooooohhhhHo",
                ".ohoohhhhhhhhoo.",
                "..ohhhhhhhhhhho.",
                "..oHhhhhhhhhhHo.",
                "..oHHhhhhhhHHHo.",
                "...oHHooooHHo...",
                "...oHo....oHo...",
                "...oHo....oHo...",
                "...oo.....oo....",
            ),
            (
                "................",
                "................",
                "................",
                "..........o..o..",
                ".........ohooho.",
                "........ohhhhho.",
                ".o.....ohhhehhho",
                "oho..ooooohhhhHo",
                ".ohoohhhhhhhhoo.",
                "..ohhhhhhhhhhho.",
                "..oHhhhhhhhhhHo.",
                "..oHHhhhhhhHHHo.",
                "...oHHooooHHo...",
                "..oHo......oHo..",
                ".oHo........oHo.",
                ".oo..........oo.",
            ),
        ),
        palette={
            "o": (34, 32, 40),
            "h": (150, 150, 162),
            "H": (104, 104, 118),
            "e": (250, 210, 70),
        },
    ),
}


@dataclass(frozen=True, slots=True)
class CharacterArt:
    """Lookup of which art a game id uses."""

    humanoids: dict[str, HumanoidStyle] = field(default_factory=lambda: HUMANOIDS)
    beasts: dict[str, BeastStyle] = field(default_factory=lambda: BEASTS)

    def has(self, key: str) -> bool:
        """True if there is art for ``key``."""
        return key in self.humanoids or key in self.beasts
