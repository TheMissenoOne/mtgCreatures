"""File I/O helpers for the build."""

import json
import os
from pathlib import Path
from typing import Any


def load_json(filepath) -> Any:
    with open(filepath, encoding="utf-8") as f:
        return json.load(f)


def write_json(data: Any, filepath, sort_keys: bool = True, indent=None) -> None:
    """Deterministic JSON written via temp file + os.replace (compact unless indent is given)."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    with open(part, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=sort_keys, indent=indent,
                  separators=(",", ":") if indent is None else None)
    os.replace(part, path)


def append_to_file(filepath, content: str) -> None:
    """Still imported by creature_converter.py; delete once that import is gone."""
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "a", encoding="utf-8") as f:
        f.write(content + "\n")
