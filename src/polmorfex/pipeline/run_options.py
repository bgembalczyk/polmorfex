"""Options shared by pipeline runs and benchmark runs."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import DEFAULT_DOWNLOADS_DIR, DEFAULT_STAGES_DIR
from polmorfex.pipeline.stage_options import StageOptions

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True, kw_only=True)
class RunOptions(StageOptions):
    """Directories and source selection shared by run-like options."""

    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    stages_dir: Path = DEFAULT_STAGES_DIR
    source_ids: frozenset[str] | None = None
