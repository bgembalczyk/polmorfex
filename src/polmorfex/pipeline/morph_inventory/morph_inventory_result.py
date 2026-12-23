"""The ``MorphInventoryResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import WORD_MORPHS_FILENAME

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.morph_stats import (
        MorphCollector,
        WrittenMorphTables,
    )


@dataclass(frozen=True, slots=True)
class MorphInventoryResult:
    """Summary of a completed morph inventory build."""

    word_morphs_path: Path
    prefixes_path: Path
    suffixes_path: Path
    interfixes_path: Path
    separators_path: Path
    clitics_path: Path
    endings_path: Path
    stems_path: Path
    morph_roles_path: Path
    summary_path: Path
    word_rows: int
    unique_words: int
    dual_analysis_words: int
    prefixes: int
    suffixes: int
    interfixes: int
    separators: int
    clitics: int
    endings: int
    stems: int
    multi_role_morphs: int
    elapsed_seconds: float

    @classmethod
    def from_run(
        cls,
        output_dir: Path,
        summary_path: Path,
        collector: MorphCollector,
        written: WrittenMorphTables,
        elapsed_seconds: float,
    ) -> MorphInventoryResult:
        """Assemble the stage result from a completed run.

        Reads the counters and table sizes from the ``collector``
        and the multi-role count from the ``written`` tables.
        """
        return cls(
            word_morphs_path=output_dir / WORD_MORPHS_FILENAME,
            prefixes_path=output_dir / "prefixes.tsv",
            suffixes_path=output_dir / "suffixes.tsv",
            interfixes_path=output_dir / "interfixes.tsv",
            separators_path=output_dir / "separators.tsv",
            clitics_path=output_dir / "clitics.tsv",
            endings_path=output_dir / "endings.tsv",
            stems_path=output_dir / "stems.tsv",
            morph_roles_path=output_dir / "morph_roles.tsv",
            summary_path=summary_path,
            word_rows=collector.coverage.total_rows,
            unique_words=collector.coverage.unique_words,
            dual_analysis_words=collector.coverage.dual_analysis_words,
            prefixes=len(collector.stats.prefixes),
            suffixes=len(collector.stats.suffixes),
            interfixes=len(collector.stats.interfixes),
            separators=len(collector.stats.separators),
            clitics=len(collector.stats.clitics),
            endings=len(collector.stats.endings),
            stems=len(collector.stats.stems),
            multi_role_morphs=written.multi_role_morphs,
            elapsed_seconds=elapsed_seconds,
        )
