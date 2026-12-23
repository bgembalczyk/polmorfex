"""The ``CliticStats`` class."""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats
from polmorfex.pipeline.morph_stats.counters import (
    add_gram_classes,
    format_counter,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.record_context import RecordContext


@dataclass(slots=True)
class CliticStats(BaseMorphStats):
    """Aggregated metadata for an agglutinative clitic morph."""

    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
    gram_classes: Counter[str] = field(default_factory=Counter)

    def record_occurrence(self, rctx: RecordContext) -> None:
        """Accumulate one clitic with the word's stems and endings."""
        rec = rctx.rec
        self.record_common(rctx)
        for piece in rec.pieces:
            if piece.role == "stem":
                self.stems.add(piece.morph)
            elif piece.role == "ending":
                self.endings.add(piece.morph)
        add_gram_classes(self.gram_classes, rec.tags)

    def count_columns(self) -> tuple[str, ...]:
        """Format the clitic counting columns for TSV output."""
        return (
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.stems)),
            str(len(self.endings)),
            format_counter(self.gram_classes),
        )
