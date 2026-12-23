"""Reader for M. Klauze's informal dog breed names."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base import Entry, Reader, cells
from polmorfex.source_modules.klauze_dog_names.functions import (
    dog_name_entries,
)

if TYPE_CHECKING:
    from collections.abc import Iterator


class KlauzeDogNamesReader(Reader):
    """Reader for M. Klauze's informal dog breed names."""

    source_id = "klauze_dog_names"
    files: ClassVar[tuple[str, ...]] = ("names.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield dog breed slang names with suffix derivations."""
        for name, gloss, kind, affix in cells(self.paths[0]):
            yield from dog_name_entries(name, gloss, kind, affix)
