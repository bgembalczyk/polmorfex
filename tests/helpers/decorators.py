"""Demo helpers for the atomic stage decorator tests."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class DemoOptions:
    """Options of the demo stage."""

    output_dir: Path


def build(options: DemoOptions | None) -> Path:
    """Write a marker file into the pending directory."""
    assert options is not None
    marker = options.output_dir / "result.txt"
    marker.write_text("done\n", encoding="utf-8")
    return marker


def named_build(options: DemoOptions | None) -> Path:
    """Write the named demo marker."""
    assert options is not None
    return options.output_dir / "named.txt"
