"""Reader for the UW Observatory of Polish Neologisms."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base import Entry, Reader, json_values
from polmorfex.source_modules.obserwatorium_uw.functions import uw_entries

if TYPE_CHECKING:
    from collections.abc import Iterator


class ObserwatoriumUwReader(Reader):
    """Reader for the UW Observatory of Polish Neologisms."""

    source_id = "obserwatorium_uw"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield neologisms, origins and links from OJ UW JSONL."""
        for entry in json_values(self.paths[0]):
            yield from uw_entries(entry)
