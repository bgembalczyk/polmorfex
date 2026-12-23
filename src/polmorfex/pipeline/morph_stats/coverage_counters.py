"""The ``CoverageCounters`` class."""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_stats.constants import TOP_PATTERNS

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.word_record import WordRecord


@dataclass(slots=True)
class CoverageCounters:
    """Count the word records seen, by source, length and pattern."""

    total_rows: int = 0
    citation_rows: int = 0
    nkjp1m_rows: int = 0
    nkjp1m_freq_total: int = 0
    unique_words: int = 0
    dual_analysis_words: int = 0
    by_analysis_source: Counter[str] = field(default_factory=Counter)
    by_morph_count: Counter[int] = field(default_factory=Counter)
    by_morph_pattern: Counter[str] = field(default_factory=Counter)
    last_word: str = ""
    last_word_counted_dual: bool = False

    def update(
        self,
        rec: WordRecord,
        *,
        in_nkjp: bool,
        types: str | None = None,
    ) -> None:
        """Count one record; words come in sorted order."""
        self.total_rows += 1
        if rec.word != self.last_word:
            self.unique_words += 1
            self.last_word = rec.word
            self.last_word_counted_dual = False
        elif not self.last_word_counted_dual:
            self.dual_analysis_words += 1
            self.last_word_counted_dual = True
        if rec.is_citation:
            self.citation_rows += 1
        if in_nkjp:
            self.nkjp1m_rows += 1
        self.nkjp1m_freq_total += rec.nkjp1m_freq
        self.by_analysis_source[rec.analysis_source] += 1
        self.by_morph_count[len(rec.pieces)] += 1
        self.by_morph_pattern[rec.types_str() if types is None else types] += 1

    def summary(self, base_lemmas: int) -> dict[str, object]:
        """Return word coverage and pattern stats for SUMMARY.yaml."""
        top_patterns = dict(self.by_morph_pattern.most_common(TOP_PATTERNS))
        return {
            "base_lemmas": base_lemmas,
            "supported_word_rows": self.total_rows,
            "supported_unique_words": self.unique_words,
            "dual_analysis_words": self.dual_analysis_words,
            "citation_rows": self.citation_rows,
            "nkjp1m_rows": self.nkjp1m_rows,
            "nkjp1m_freq_total": self.nkjp1m_freq_total,
            "by_analysis_source": dict(
                sorted(self.by_analysis_source.items())
            ),
            "by_morph_count": {
                str(count): total
                for count, total in sorted(self.by_morph_count.items())
            },
            "top_morph_patterns": top_patterns,
        }
