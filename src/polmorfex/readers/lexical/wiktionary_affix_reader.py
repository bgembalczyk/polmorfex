"""Readers for Wiktionary prefix and suffix example tables."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.core.functions import split_tsv_line
from polmorfex.readers.base import Reader, text_lines
from polmorfex.readers.lexical.functions import wiktionary_affix_entries

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base import Entry


class WiktionaryAffixReader(Reader):
    """Shared base for Wiktionary prefix and suffix example tables."""

    affix_kind_name: ClassVar[str]

    @override
    def read(self) -> Iterator[Entry]:
        """Yield example words annotated with their affix."""
        rows = text_lines(self.paths[0])
        header = split_tsv_line(next(rows))
        examples = header.index("examples")
        for line in rows:
            row_cells = split_tsv_line(line)
            yield from wiktionary_affix_entries(
                row_cells[0],
                row_cells[examples],
                self.affix_kind_name,
            )


class WiktionaryPrefixesReader(WiktionaryAffixReader):
    """Reader for the Wiktionary Polish prefixes table."""

    source_id = "wiktionary_prefixes"
    files: ClassVar[tuple[str, ...]] = ("prefixes.tsv",)
    affix_kind_name = "prefix"


class WiktionarySuffixesReader(WiktionaryAffixReader):
    """Reader for the Wiktionary Polish suffixes table."""

    source_id = "wiktionary_suffixes"
    files: ClassVar[tuple[str, ...]] = ("suffixes.tsv",)
    affix_kind_name = "suffix"
