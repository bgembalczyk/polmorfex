"""Dataclasses of the ``morph_stats`` stage."""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.source_flags import format_short_sources
from polmorfex.pipeline.morph_stats.constants import DEFAULT_EXAMPLE_LIMIT
from polmorfex.pipeline.morph_stats.counters import (
    add_example,
    add_pos,
    format_counter,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.types import ExampleKey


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
        rctx: RecordContext,
        *,
        example_limit: int = DEFAULT_EXAMPLE_LIMIT,
    ) -> None:
        """Accumulate counts, POS, word length, frequency, examples."""
        rec = rctx.rec
        self.total_words += 1
        self.sources |= rctx.example[4]
        self.lemmas.add(rec.base_lemma)
        add_pos(self.word_pos, rec.pos)
        self.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            self.nkjp1m_words += 1
        self.nkjp1m_freq_sum += rec.nkjp1m_freq
        add_example(self.examples, rctx.example, example_limit)

    def usage_columns(self) -> tuple[str, str, str, str]:
        """Format shared trailing usage columns for TSV output."""
        avg_len = f"{self.word_len_sum / self.total_words:.2f}"
        return (
            format_counter(self.word_pos),
            avg_len,
            str(self.nkjp1m_words),
            str(self.nkjp1m_freq_sum),
        )


@dataclass(slots=True)
class CliticStats(BaseMorphStats):
    """Aggregated metadata for an agglutinative clitic morph."""

    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
    gram_classes: Counter[str] = field(default_factory=Counter)


@dataclass(frozen=True, slots=True)
class DerivPosIndex:
    """Derivational ``source_pos``/``target_pos`` by lemma."""

    source_pos: dict[str, set[str]]
    target_pos: dict[str, set[str]]


@dataclass(frozen=True, slots=True)
class DerivationalSplits:
    """Active derivational segmentation maps for span construction."""

    prefix: dict[str, str]
    suffix: dict[str, str]
    prefix_suffix: dict[str, str]


@dataclass(slots=True)
class EndingStats(BaseMorphStats):
    """Aggregated metadata for a single inflectional ending morph."""

    citation_words: int = 0
    inflected_words: int = 0
    stems: set[str] = field(default_factory=set)
    prefixed_words: int = 0
    gram_classes: Counter[str] = field(default_factory=Counter)


@dataclass(slots=True)
class InterfixStats(BaseMorphStats):
    """Aggregated metadata for a single compound interfix morph."""

    compound_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    left_stems: set[str] = field(default_factory=set)
    right_stems: set[str] = field(default_factory=set)


@dataclass(frozen=True, slots=True)
class MorphPiece:
    """Single typed morph segment in a decomposed word."""

    morph: str
    role: str
    origin: str = ""
    canonical: str = ""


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


@dataclass(frozen=True, slots=True)
class RecordContext:
    """Flags and example of the word record being counted."""

    rec: WordRecord
    example: ExampleKey
    in_nkjp: bool
    is_compound: bool
    is_adverb: bool
    is_infl: bool
    is_deriv_only: bool
    is_uninflected: bool
    word_prefixes: list[str]
    word_suffixes: list[str]
    word_endings: list[str]


@dataclass(slots=True)
class SeparatorStats(BaseMorphStats):
    """Aggregated metadata for an orthographic separator morph."""

    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)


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


@dataclass(frozen=True, slots=True)
class TypedSpan:
    """Character span inside a base lemma with its morph role."""

    start: int
    end: int
    role: str
    canonical: str = ""


@dataclass(frozen=True, slots=True)
class WordRecord:
    """Complete decomposed word record streamed into morph tables."""

    word: str
    base_lemma: str
    pieces: tuple[MorphPiece, ...]
    analysis_source: str
    is_citation: bool
    pos: str
    source_mask: int
    nkjp1m_freq: int = 0
    tags: str = ""
    zero_ending: bool = False
    has_infl_prefix: bool = False
    # Sources of each fact the analysis rests on (a cut of the lemma,
    # the inflection); a sample may show the row only if all are public.
    facts: tuple[int, ...] = ()

    def shown_mask(self, public: int) -> int:
        """Return the sources a public sample may name for this row."""
        if all(fact & public for fact in self.facts):
            return self.source_mask
        return 0

    def morphs_str(self) -> str:
        """Render surface morphs joined by ``+``."""
        return MORPH_SEPARATOR.join(piece.morph for piece in self.pieces)

    def types_str(self) -> str:
        """Render aligned morph roles joined by ``+``."""
        return MORPH_SEPARATOR.join(piece.role for piece in self.pieces)

    def as_tsv_tuple(self) -> tuple[str, ...]:
        """Serialize record into a ``word_morphs.tsv`` row."""
        return (
            self.word,
            self.base_lemma,
            self.morphs_str(),
            self.types_str(),
            str(len(self.pieces)),
            self.analysis_source,
            "1" if self.is_citation else "0",
            self.pos or EMPTY_CELL,
            format_short_sources(self.source_mask),
            str(self.nkjp1m_freq),
            self.tags or EMPTY_CELL,
        )
