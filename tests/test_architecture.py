"""Guards the layering rules described in the README."""

import ast
from pathlib import Path

import rpg

PACKAGE_ROOT = Path(rpg.__file__).parent

# Lower layers must never import from the layers listed against them.
FORBIDDEN = {
    "core": {"pygame", "rpg.data", "rpg.entities", "rpg.systems", "rpg.world", "rpg.ui"},
    "entities": {"pygame", "rpg.world", "rpg.ui"},
    "data": {"pygame", "rpg.systems", "rpg.world", "rpg.ui"},
    "systems": {"pygame", "rpg.ui"},
    "world": {"pygame", "rpg.ui"},
}


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_layers_respect_dependency_rules() -> None:
    violations = []
    for layer, forbidden in FORBIDDEN.items():
        for path in (PACKAGE_ROOT / layer).rglob("*.py"):
            for module in imported_modules(path):
                if any(module == f or module.startswith(f + ".") for f in forbidden):
                    violations.append(f"{path.relative_to(PACKAGE_ROOT)} imports {module}")
    assert violations == []
