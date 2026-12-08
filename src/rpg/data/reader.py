"""Typed, error-reporting access to parsed JSON objects.

Shared by the content loader and the save system so both validate input the
same way and report problems as ``<source>.<field>: <message>``.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, TypeVar

from rpg.core.errors import DataError
from rpg.data.definitions import Color

T = TypeVar("T")


class JsonReader:
    """Typed accessor over a JSON object that reports errors with their location."""

    def __init__(self, data: Any, source: str) -> None:
        if not isinstance(data, dict):
            raise DataError(source, f"expected an object, got {type(data).__name__}")
        self._data: dict[str, Any] = data
        self.source = source

    def _get(self, key: str, kind: type[T] | tuple[type, ...], default: Any = ...) -> Any:
        if key not in self._data:
            if default is ...:
                raise DataError(self.source, f"missing required field '{key}'")
            return default
        value = self._data[key]
        # bool is a subclass of int; reject it where a number is expected.
        if isinstance(value, bool) and bool not in (kind if isinstance(kind, tuple) else (kind,)):
            raise DataError(self.source, f"field '{key}' must not be a boolean")
        if not isinstance(value, kind):
            raise DataError(self.source, f"field '{key}' has the wrong type")
        return value

    def string(self, key: str, default: str | None = None) -> str:
        """Read a string field."""
        return str(self._get(key, str, ... if default is None else default))

    def opt_string(self, key: str) -> str | None:
        """Read an optional string field."""
        value = self._get(key, str, None)
        return None if value is None else str(value)

    def integer(self, key: str, default: int | None = None, minimum: int | None = None) -> int:
        """Read an integer field, optionally enforcing a minimum."""
        value = int(self._get(key, int, ... if default is None else default))
        if minimum is not None and value < minimum:
            raise DataError(self.source, f"field '{key}' must be >= {minimum}")
        return value

    def number(self, key: str, default: float | None = None, minimum: float | None = None) -> float:
        """Read a numeric field as a float, optionally enforcing a minimum."""
        value = float(self._get(key, (int, float), ... if default is None else default))
        if minimum is not None and value < minimum:
            raise DataError(self.source, f"field '{key}' must be >= {minimum}")
        return value

    def boolean(self, key: str, default: bool | None = None) -> bool:
        """Read a boolean field."""
        return bool(self._get(key, bool, ... if default is None else default))

    def array(self, key: str, default: list[Any] | None = None) -> list[Any]:
        """Read a list field."""
        return list(self._get(key, list, ... if default is None else default))

    def obj(self, key: str, default: dict[str, Any] | None = None) -> JsonReader:
        """Read a nested object field."""
        value = self._get(key, dict, ... if default is None else default)
        return JsonReader(value, f"{self.source}.{key}")

    def items(self) -> Iterator[tuple[str, JsonReader]]:
        """Iterate over (key, nested object) pairs."""
        for key, value in self._data.items():
            yield key, JsonReader(value, f"{self.source}.{key}")

    def raw(self, key: str) -> Any:
        """The untyped value of ``key``.

        Raises:
            DataError: If the field is missing.
        """
        return self._get(key, object)

    def fields(self) -> list[str]:
        """The object's keys, in order."""
        return list(self._data)

    def has(self, key: str) -> bool:
        """Return True if the object contains ``key``."""
        return key in self._data

    def color(self, key: str) -> Color:
        """Read an ``[r, g, b]`` colour with components in 0-255."""
        raw = self.array(key)
        if len(raw) != 3 or not all(isinstance(c, int) and 0 <= c <= 255 for c in raw):
            raise DataError(self.source, f"field '{key}' must be [r, g, b] with values 0-255")
        return (raw[0], raw[1], raw[2])

    def coord(self, key: str) -> tuple[int, int]:
        """Read a ``[col, row]`` tile coordinate."""
        raw = self.array(key)
        if len(raw) != 2 or not all(isinstance(c, int) and not isinstance(c, bool) for c in raw):
            raise DataError(self.source, f"field '{key}' must be [col, row] integers")
        return (raw[0], raw[1])
