"""The ``_RecordContext`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.types import ExampleKey
    from polmorfex.pipeline.morph_stats.word_record import WordRecord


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
