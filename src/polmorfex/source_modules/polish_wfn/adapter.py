"""The Stage 00c adapter of ``polish_wfn``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import Node

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.lifted_tables.row import Row


def wfn(row: Row) -> Iterator[Entry]:
    """Parse a Polish WFN row into an entry with its node and parent."""
    word, parent = text(row, "word"), text(row, "parent_word")
    link = row["parent_id"] != ""
    yield Entry(
        word,
        links=((word, parent, "derivation"),) if link else (),
        node=Node(row["node_id"], row["parent_id"]),
    )
