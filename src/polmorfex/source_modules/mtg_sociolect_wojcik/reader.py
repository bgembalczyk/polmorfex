"""Reader for A. Wójcik's MtG sociolect dictionary thesis."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base.reader import Reader
from polmorfex.source_modules._families.token_corpora.adapter import tokens
from polmorfex.source_modules.mtg_sociolect_wojcik.constants import (
    MTG_ENTRY,
    MTG_METADATA,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base.entry import Entry


class MtgSociolectWojcikReader(Reader):
    """Reader for A. Wójcik's MtG sociolect dictionary thesis."""

    source_id = "mtg_sociolect_wojcik"
    files: ClassVar[tuple[str, ...]] = ("slownik.txt",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield tokens from the dictionary section of the thesis."""
        text = self.paths[0].read_text(encoding="utf-8")
        entry = MTG_ENTRY.search(text)
        if entry is None:
            msg = f"No dictionary entry found in {self.paths[0]}"
            raise ValueError(msg)
        yield from tokens(MTG_METADATA.sub(" ", text[entry.start() :]))
