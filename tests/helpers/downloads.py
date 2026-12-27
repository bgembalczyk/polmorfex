"""Helpers for the downloads-guard tests (REF-426)."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class GuardOptions:
    """Options of the guard demo stage."""

    output_dir: Path


def write_marker(options: GuardOptions | None) -> Path:
    """Write a marker file into the pending directory."""
    assert options is not None
    marker = options.output_dir / "result.txt"
    marker.write_text("done\n", encoding="utf-8")
    return marker
