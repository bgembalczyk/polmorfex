"""The ``Pair`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import read_columns
from polmorfex.core.morphology import SplitReason, split_prefix, split_suffix
from polmorfex.core.source_flags import mask_from_csv

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.core.types import Split


@dataclass(frozen=True, slots=True)
class Pair:
    """A word pair with its morpheme, split and sources."""

    word: str
    base: str
    relation: str
    morpheme: str
    affix_type: str
    split: Split | SplitReason
    sources: int

    @classmethod
    def from_table(
        cls,
        path: Path,
        relation: str,
        sources_column: str,
    ) -> Iterator[Pair]:
        """Yield pairs from ``path`` with their affix split."""
        columns = (
            "word",
            "base_lemma",
            "morpheme",
            "affix_type",
            sources_column,
        )
        for word, base, morpheme, affix_type, sources in read_columns(
            path, columns
        ):
            if affix_type == "suffix":
                split = split_suffix(word, base, morpheme)
            elif affix_type == "prefix":
                split = split_prefix(word, base, morpheme)
            else:
                msg = f"Unsupported affix_type '{affix_type}' in {path}"
                raise ValueError(msg)
            yield cls(
                word,
                base,
                relation,
                morpheme,
                affix_type,
                split,
                mask_from_csv(sources),
            )
