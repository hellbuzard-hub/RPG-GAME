"""Item icons (16x16). Similar items share a shape with a different palette."""

from __future__ import annotations

from dataclasses import dataclass

from rpg.ui.art.pixelart import Color

_O: Color = (28, 22, 30)

FLASK = (
    "................",
    "......oooo......",
    "......occo......",
    ".....oowwoo.....",
    "......owwo......",
    ".....owwwwo.....",
    "....owrrrrwo....",
    "...owrrrrrrro...",
    "...owrrrrrrRo...",
    "...orrrrrrrRo...",
    "...orrrrrrRRo...",
    "....oRRRRRRo....",
    ".....oooooo.....",
    "................",
    "................",
    "................",
)
SWORD = (
    "................",
    ".............oo.",
    "............owwo",
    "...........owWo.",
    "..........owWo..",
    ".........owWo...",
    "........owWo....",
    ".......owWo.....",
    "...oo.owWo......",
    "...ogoowo.......",
    "....oggo........",
    "...ohoogo.......",
    "..oho..oo.......",
    ".oho............",
    ".oo.............",
    "................",
)
DAGGERS = (
    "................",
    "..oo........oo..",
    "..owo......owo..",
    "...owo....owo...",
    "....owo..owo....",
    ".....owWWwo.....",
    "......oWWo......",
    ".....owWWwo.....",
    "....ogo..ogo....",
    "...ogo....ogo...",
    "..oho......oho..",
    ".oho........oho.",
    ".oo..........oo.",
    "................",
    "................",
    "................",
)
TUNIC = (
    "................",
    "................",
    "....oo....oo....",
    "...ocCo..oCco...",
    "..occCCooCCcco..",
    "..occcccccccco..",
    "..ooccccccccoo..",
    "....occcccco....",
    "....oCccccCo....",
    "....obbbbbbo....",
    "....occcccco....",
    "....oCccccCo....",
    "....oooooooo....",
    "................",
    "................",
    "................",
)
BLOB = (
    "................",
    "................",
    "................",
    "................",
    "......oooo......",
    "....oohhhhoo....",
    "...ohwwhhhhho...",
    "..ohwwhhhhhhho..",
    "..ohhhhhhhhhho..",
    "..oHhhhhhhhhHo..",
    "...oHHHHHHHHo...",
    "....oooooooo....",
    "................",
    "................",
    "................",
    "................",
)
PELT = (
    "................",
    "................",
    "................",
    "...oo......oo...",
    "..ohho....ohho..",
    "...ohhoooohho...",
    "....ohhhhhho....",
    "...ohhHhhHhho...",
    "...ohhhhhhhho...",
    "...ohHhhhhHho...",
    "...ohhhhhhhho...",
    "..ohho....ohho..",
    "...oo......oo...",
    "................",
    "................",
    "................",
)
BONE = (
    "................",
    "................",
    "................",
    "...........oo...",
    "..........owwo..",
    ".........owwo...",
    "........owWo....",
    ".......owWo.....",
    "......owWo......",
    ".....owWo.......",
    "....owwo........",
    "...owwo.........",
    "....oo..........",
    "................",
    "................",
    "................",
)


@dataclass(frozen=True, slots=True)
class Icon:
    """An icon shape and the palette it is drawn with."""

    rows: tuple[str, ...]
    palette: dict[str, Color]


def _flask(liquid: Color, shadow: Color) -> Icon:
    return Icon(
        FLASK, {"o": _O, "c": (150, 104, 62), "w": (220, 236, 240), "r": liquid, "R": shadow}
    )


def _blade(steel: Color, edge: Color, guard: Color, handle: Color) -> Icon:
    return Icon(SWORD, {"o": _O, "w": steel, "W": edge, "g": guard, "h": handle})


def _tunic(main: Color, shadow: Color, belt: Color) -> Icon:
    return Icon(TUNIC, {"o": _O, "c": main, "C": shadow, "b": belt})


ICONS: dict[str, Icon] = {
    "health_potion": _flask((214, 52, 60), (150, 30, 44)),
    "greater_potion": _flask((176, 72, 214), (116, 42, 150)),
    "rusty_sword": _blade((190, 168, 150), (150, 100, 70), (120, 96, 60), (90, 60, 40)),
    "iron_sword": _blade((214, 222, 236), (150, 160, 182), (226, 186, 76), (110, 70, 44)),
    "twin_daggers": Icon(
        DAGGERS,
        {
            "o": _O,
            "w": (206, 214, 228),
            "W": (150, 158, 176),
            "g": (96, 60, 120),
            "h": (70, 50, 40),
        },
    ),
    "leather_armor": _tunic((150, 104, 64), (108, 72, 44), (60, 44, 32)),
    "chainmail": _tunic((168, 174, 190), (116, 122, 140), (90, 70, 50)),
    "slime_gel": Icon(
        BLOB, {"o": (24, 60, 34), "h": (96, 206, 116), "H": (58, 150, 80), "w": (206, 250, 210)}
    ),
    "wolf_pelt": Icon(PELT, {"o": _O, "h": (150, 150, 162), "H": (104, 104, 118)}),
    "bone_shard": Icon(BONE, {"o": (90, 84, 70), "w": (236, 230, 210), "W": (186, 178, 158)}),
}
