"""The ``RecordContext`` class."""

from dataclasses import dataclass
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.morphology import ZERO_ENDING
from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.morph_stats.constants import (
    DERIV_ONLY_SOURCES,
    INFL_SOURCES,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.word_record import WordRecord
    from polmorfex.pipeline.types import ExampleKey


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

    @classmethod
    def from_record(
        cls,
        rec: WordRecord,
        public_sources: int,
        *,
        morphs: str | None = None,
        shown_mask: int | None = None,
    ) -> RecordContext:
        """Build the counting context from one word record."""
        in_nkjp = bool(rec.source_mask & SourceFlag.NKJP1M)
        word_prefixes: list[str] = []
        word_suffixes: list[str] = []
        word_endings: list[str] = []
        for piece in rec.pieces:
            if piece.role == "prefix":
                word_prefixes.append(intern(piece.morph))
            elif piece.role == "suffix":
                word_suffixes.append(intern(piece.morph))
            elif piece.role == "ending":
                word_endings.append(intern(piece.morph))
        if rec.zero_ending:
            word_endings.append(ZERO_ENDING)
        return cls(
            rec=rec,
            example=(
                0 if in_nkjp else 1,
                -rec.nkjp1m_freq,
                len(rec.word),
                rec.morphs_str() if morphs is None else morphs,
                rec.shown_mask(public_sources)
                if shown_mask is None
                else shown_mask,
            ),
            in_nkjp=in_nkjp,
            is_compound="compound" in rec.analysis_source,
            is_adverb="adverb" in rec.analysis_source,
            is_infl=rec.analysis_source in INFL_SOURCES,
            is_deriv_only=rec.analysis_source in DERIV_ONLY_SOURCES,
            is_uninflected=rec.analysis_source == "03d_uninflected",
            word_prefixes=word_prefixes,
            word_suffixes=word_suffixes,
            word_endings=word_endings,
        )
