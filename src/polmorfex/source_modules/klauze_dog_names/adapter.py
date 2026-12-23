"""The Stage 00c adapter of ``klauze_dog_names``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.source_modules.klauze_dog_names.functions import (
    dog_name_entries,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row
    from polmorfex.readers import Entry


def dog(row: Row) -> Iterator[Entry]:
    """Parse a dog-name row into entries."""
    yield from dog_name_entries(
        *(text(row, key) for key in ("derivative", "gloss", "type", "affix"))
    )
