"""Helpers for reading JSONL files (REF-397)."""

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read objects from a JSON Lines file."""
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
