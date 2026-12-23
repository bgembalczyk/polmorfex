"""The ``MorphCollector`` class."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_stats.coverage_counters import CoverageCounters
from polmorfex.pipeline.morph_stats.morph_recorder import MorphRecorder
from polmorfex.pipeline.morph_stats.morph_table_writer import (
    MorphTableWriter,
)
from polmorfex.pipeline.morph_stats.role_stats import RoleStats

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.morph_stats.dataclasses import WrittenMorphTables
    from polmorfex.pipeline.morph_stats.deriv_pos_index import DerivPosIndex
    from polmorfex.pipeline.morph_stats.word_record import WordRecord


class MorphCollector:
    """Wire the recorder and the table writer to one set of stats."""

    def __init__(
        self,
        base_lemmas: set[str],
        deriv_pos: DerivPosIndex,
        public_sources: int,
    ) -> None:
        """Create the accumulators, the recorder and the writer."""
        self.base_lemmas = base_lemmas
        self.public_sources = public_sources
        self.stats = RoleStats()
        self.coverage = CoverageCounters()
        self._recorder = MorphRecorder(
            self.stats, self.coverage, public_sources
        )
        self._writer = MorphTableWriter(
            self.stats, base_lemmas, deriv_pos, public_sources
        )

    def record(
        self,
        rec: WordRecord,
        *,
        morphs: str | None = None,
        types: str | None = None,
        shown_mask: int | None = None,
    ) -> None:
        """Update global and per-morph stats from one ``WordRecord``."""
        self._recorder.record(
            rec, morphs=morphs, types=types, shown_mask=shown_mask
        )

    def write_morph_tables(
        self,
        output_dir: Path,
        stem_sample_modulus: int,
    ) -> WrittenMorphTables:
        """Write all eight morph tables and return summary metadata."""
        return self._writer.write_morph_tables(output_dir, stem_sample_modulus)

    def coverage_summary(self) -> dict[str, object]:
        """Return word coverage and pattern stats for SUMMARY.yaml."""
        return self.coverage.summary(len(self.base_lemmas))
