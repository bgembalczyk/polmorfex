"""The Stage 00c adapter of ``morphynet``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import records, tabular
from polmorfex.source_modules.morphynet.reader import MorphyNetReader

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.types import Normalized, Row


def morphynet(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the rows of the MorphyNet derivations."""
    for row in records(rows):
        entries = tabular(
            row,
            (
                "source_word",
                "target_word",
                "source_pos",
                "target_pos",
                "morpheme",
                "affix_type",
            ),
            MorphyNetReader.parse_entries,
        )
        for entry, field in zip(
            entries, ("source_word", "target_word"), strict=True
        ):
            yield entry, {**row, "source_field": field}
