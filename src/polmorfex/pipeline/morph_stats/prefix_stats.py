"""The ``PrefixStats`` class."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.record_context import RecordContext


@dataclass(slots=True)
class PrefixStats(BaseMorphStats):
    """Aggregated metadata for a single prefix morph."""

    kinds: set[str] = field(default_factory=set)
    deriv_lemmas: set[str] = field(default_factory=set)
    infl_words: int = 0
    propagated_words: int = 0
    adverb_words: int = 0
    compound_words: int = 0
    next_morphs: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        origin: str,
        next_morph: str | None,
    ) -> None:
        """Accumulate one prefix occurrence with kind and adjacency."""
        rec = rctx.rec
        self.record_common(rctx)
        if origin == "inflectional":
            self.kinds.add("inflectional")
            self.infl_words += 1
        else:
            self.kinds.add("derivational")
            self.deriv_lemmas.add(rec.base_lemma)
            if origin == "propagated":
                self.propagated_words += 1
        if rctx.is_adverb:
            self.adverb_words += 1
        if rctx.is_compound:
            self.compound_words += 1
        if next_morph is not None:
            self.next_morphs.add(next_morph)

    def count_columns(self) -> tuple[str, ...]:
        """Format the prefix counting columns for TSV output."""
        kind = (
            "both"
            if self.kinds == {"derivational", "inflectional"}
            else ",".join(sorted(self.kinds))
        )
        return (
            kind,
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.deriv_lemmas)),
            str(self.infl_words),
            str(self.propagated_words),
            str(self.adverb_words),
            str(self.compound_words),
            str(len(self.next_morphs)),
        )
