"""The ``BaseMorphStats`` class."""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats._record_context import _RecordContext
    from polmorfex.pipeline.morph_stats.types import ExampleKey
from polmorfex.pipeline.morph_stats.constants import DEFAULT_EXAMPLE_LIMIT
from polmorfex.pipeline.morph_stats.functions import (
    _add_example,
    _add_pos,
    _format_counter,
)


@dataclass(slots=True)
class BaseMorphStats:
    """Common usage metrics tracked for every morph role."""

    total_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[ExampleKey] = field(default_factory=list)
    sources: int = 0

    def record_common(
        self,
        rctx: _RecordContext,
        *,
        example_limit: int = DEFAULT_EXAMPLE_LIMIT,
    ) -> None:
        """Accumulate counts, POS, word length, frequency, examples."""
        rec = rctx.rec
        self.total_words += 1
        self.sources |= rec.source_mask
        self.lemmas.add(rec.base_lemma)
        _add_pos(self.word_pos, rec.pos)
        self.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            self.nkjp1m_words += 1
        self.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(self.examples, rctx.example, example_limit)

    def usage_columns(self) -> tuple[str, str, str, str]:
        """Format shared trailing usage columns for TSV output."""
        avg_len = f"{self.word_len_sum / self.total_words:.2f}"
        return (
            _format_counter(self.word_pos),
            avg_len,
            str(self.nkjp1m_words),
            str(self.nkjp1m_freq_sum),
        )
