"""The ``SuffixStats`` class."""

from dataclasses import dataclass, field
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.record_context import RecordContext


@dataclass(slots=True)
class SuffixStats(BaseMorphStats):
    """Aggregated metadata for a single surface suffix morph."""

    kinds: set[str] = field(default_factory=set)
    canonical_forms: set[str] = field(default_factory=set)
    deriv_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    adverb_words: int = 0
    compound_words: int = 0
    prev_morphs: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        origin: str,
        canonical: str,
        prev_morph: str | None,
    ) -> None:
        """Accumulate one suffix occurrence with kind and adjacency."""
        rec = rctx.rec
        self.record_common(rctx)
        if origin == "adverbial":
            self.kinds.add("adverbial")
            self.adverb_words += 1
        elif origin == "derivational_clipped":
            self.kinds.add("derivational_clipped")
            self.deriv_lemmas.add(rec.base_lemma)
            if rctx.is_adverb:
                self.adverb_words += 1
            else:
                self.propagated_words += 1
        else:
            self.kinds.add("derivational")
            self.deriv_lemmas.add(rec.base_lemma)
            if origin == "propagated":
                self.propagated_words += 1
            if rctx.is_adverb:
                self.adverb_words += 1
        if canonical:
            self.canonical_forms.add(intern(canonical))
        if rctx.is_compound:
            self.compound_words += 1
        if prev_morph is not None:
            self.prev_morphs.add(prev_morph)

    def count_columns(self) -> tuple[str, ...]:
        """Format the suffix counting columns for TSV output."""
        canon = (
            ",".join(sorted(self.canonical_forms))
            if self.canonical_forms
            else EMPTY_CELL
        )
        return (
            ",".join(sorted(self.kinds)),
            canon,
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.deriv_lemmas)),
            str(self.propagated_words),
            str(self.adverb_words),
            str(self.compound_words),
            str(len(self.prev_morphs)),
        )
