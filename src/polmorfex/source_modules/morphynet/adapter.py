"""The Stage 00c adapter of ``morphynet``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.functions import records, tabular
from polmorfex.pipeline.normalized_words.normalized import Normalized
from polmorfex.readers.base.entry import Entry

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


def morphynet_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
    """Read base and derived entries from MorphyNet TSV rows."""
    for line in lines_iter:
        base, word, base_pos, word_pos, affix, affix_type = line.split("\t")
        yield Entry(base, base, base_pos)
        yield Entry(
            word,
            word,
            word_pos,
            affix=f"{affix}:{affix_type}",
            links=((word, base, "derivation"),),
            base_pos=base_pos,
        )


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
            morphynet_entries,
        )
        for entry, field in zip(
            entries, ("source_word", "target_word"), strict=True
        ):
            yield Normalized(entry, Row({**row, "source_field": field}))
