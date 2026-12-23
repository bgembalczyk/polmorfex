"""The ``WordRecord`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.source_flags import format_short_sources

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.dataclasses import MorphPiece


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

    def as_tsv_tuple(
        self,
        *,
        morphs: str | None = None,
        types: str | None = None,
    ) -> tuple[str, ...]:
        """Serialize record into a ``word_morphs.tsv`` row."""
        return (
            self.word,
            self.base_lemma,
            self.morphs_str() if morphs is None else morphs,
            self.types_str() if types is None else types,
            str(len(self.pieces)),
            self.analysis_source,
            "1" if self.is_citation else "0",
            self.pos or EMPTY_CELL,
            format_short_sources(self.source_mask),
            str(self.nkjp1m_freq),
            self.tags or EMPTY_CELL,
        )

    def ending_stem(self, idx: int) -> str | None:
        """Return the morph before the ending at ``idx``, if any."""
        if idx <= 0:
            return None
        prev = idx - 1
        if prev > 0 and self.pieces[prev].role == "separator":
            prev -= 1
        return self.pieces[prev].morph
