"""Options shared by every pipeline stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import DEFAULT_SOURCES_DIR

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True, kw_only=True)
class StageOptions:
    """Source directory and worker count shared by stage options."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    workers: int | None = None
