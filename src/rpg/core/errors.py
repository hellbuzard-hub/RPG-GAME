"""Exception hierarchy for the game.

Every error raised deliberately by game code derives from :class:`GameError`,
so callers can catch game failures without swallowing programming bugs.
"""


class GameError(Exception):
    """Base class for all expected game errors."""


class DataError(GameError):
    """Game content (JSON data) is missing, malformed or inconsistent."""

    def __init__(self, source: str, message: str) -> None:
        super().__init__(f"{source}: {message}")
        self.source = source


class InventoryError(GameError):
    """An inventory operation could not be completed."""


class SaveError(GameError):
    """A save file could not be written or read."""


class QuestError(GameError):
    """A quest action isn't possible right now (not finished, no room for rewards, ...)."""


class ShopError(GameError):
    """A purchase or sale isn't possible (not enough gold, no room, ...)."""
