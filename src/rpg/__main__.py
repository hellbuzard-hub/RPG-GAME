"""Command-line entry point: ``python -m rpg`` or ``emberfall``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rpg import __version__
from rpg.core.errors import DataError
from rpg.data.loader import load_game_data
from rpg.systems.save_load import default_save_path


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="emberfall", description="A real-time fantasy RPG.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--data-dir", type=Path, default=None, help="load content from this folder instead"
    )
    parser.add_argument("--save-file", type=Path, default=None, help="where to save the game")
    parser.add_argument(
        "--check-data", action="store_true", help="validate game content and exit (no window)"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Validate content, then launch the game. Returns a process exit code."""
    args = _parse_args(argv)
    try:
        data = load_game_data(args.data_dir)
    except DataError as exc:
        print(f"Game data error: {exc}", file=sys.stderr)
        return 1
    if args.check_data:
        print(
            f"OK: {len(data.items)} items, {len(data.enemies)} enemies, "
            f"{len(data.classes)} classes, {len(data.maps)} maps"
        )
        return 0

    from rpg.ui.app import App  # imported late so --check-data works without a display

    App(data, args.save_file or default_save_path()).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
