"""The ``StemStats`` class."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.record_context import RecordContext


@dataclass(slots=True)
class StemStats(BaseMorphStats):
    """Aggregated metadata for a single stem morph."""

    infl_words: int = 0
    deriv_only_words: int = 0
    compound_left_words: int = 0
    compound_right_words: int = 0
    adverb_words: int = 0
    uninflected_words: int = 0
    prefixes: set[str] = field(default_factory=set)
    suffixes: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        prev_role: str | None,
        next_role: str | None,
    ) -> None:
        """Accumulate one stem with role counts and affix sets."""
        self.record_common(rctx)
        if rctx.is_infl:
            self.infl_words += 1
        elif rctx.is_deriv_only:
            self.deriv_only_words += 1
        elif rctx.is_adverb:
            self.adverb_words += 1
        elif rctx.is_uninflected:
            self.uninflected_words += 1
        if next_role == "interfix":
            self.compound_left_words += 1
        if prev_role == "interfix":
            self.compound_right_words += 1
        self.prefixes.update(rctx.word_prefixes)
        self.suffixes.update(rctx.word_suffixes)
        self.endings.update(rctx.word_endings)

    def count_columns(self) -> tuple[str, ...]:
        """Format the stem counting columns for TSV output."""
        return (
            str(self.total_words),
            str(len(self.lemmas)),
            str(self.infl_words),
            str(self.deriv_only_words),
            str(self.compound_left_words),
            str(self.compound_right_words),
            str(self.adverb_words),
            str(self.uninflected_words),
            str(len(self.prefixes)),
            str(len(self.suffixes)),
            str(len(self.endings)),
        )
