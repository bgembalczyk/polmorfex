"""The ``InterfixStats`` class."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats
from polmorfex.pipeline.morph_stats.constants import INTERFIX_EXAMPLE_LIMIT

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.record_context import RecordContext


@dataclass(slots=True)
class InterfixStats(BaseMorphStats):
    """Aggregated metadata for a single compound interfix morph."""

    compound_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    left_stems: set[str] = field(default_factory=set)
    right_stems: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        left_morph: str | None,
        right_morph: str | None,
    ) -> None:
        """Accumulate one interfix with its stems and propagation."""
        rec = rctx.rec
        self.record_common(rctx, example_limit=INTERFIX_EXAMPLE_LIMIT)
        self.compound_lemmas.add(rec.base_lemma)
        if rctx.is_infl or rctx.is_adverb:
            self.propagated_words += 1
        if left_morph is not None:
            self.left_stems.add(left_morph)
        if right_morph is not None:
            self.right_stems.add(right_morph)

    def count_columns(self) -> tuple[str, ...]:
        """Format the interfix counting columns for TSV output."""
        return (
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.compound_lemmas)),
            str(self.propagated_words),
            str(len(self.left_stems)),
            str(len(self.right_stems)),
        )
