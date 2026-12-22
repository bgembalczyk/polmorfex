"""The ``EndingStats`` class."""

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
class EndingStats(BaseMorphStats):
    """Aggregated metadata for a single inflectional ending morph."""

    citation_words: int = 0
    inflected_words: int = 0
    stems: set[str] = field(default_factory=set)
    prefixed_words: int = 0
    gram_classes: Counter[str] = field(default_factory=Counter)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        stem: str | None,
    ) -> None:
        """Accumulate one ending with citation, stem and classes."""
        rec = rctx.rec
        self.record_common(rctx)
        if rec.is_citation:
            self.citation_words += 1
        else:
            self.inflected_words += 1
        if stem is not None:
            self.stems.add(stem)
        if rec.has_infl_prefix:
            self.prefixed_words += 1
        add_gram_classes(self.gram_classes, rec.tags)

    def count_columns(self) -> tuple[str, ...]:
        """Format the ending counting columns for TSV output."""
        return (
            str(self.total_words),
            str(self.citation_words),
            str(self.inflected_words),
            str(len(self.lemmas)),
            str(len(self.stems)),
            str(self.prefixed_words),
            format_counter(self.gram_classes),
        )
