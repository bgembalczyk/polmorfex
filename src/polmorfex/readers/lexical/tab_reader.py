"""Readers for Morfeusz ``.tab`` inflectional dictionaries."""

from typing import TYPE_CHECKING, override

from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers.base import Entry, Parser, iter_tab_rows, tab_meta
from polmorfex.readers.lexical.constants import COMMON_NAME
from polmorfex.readers.lexical.parsers import parse_tab
from polmorfex.readers.lexical.source_input_reader import SourceInputReader

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


class TabReader(SourceInputReader):
    """Shared base for Morfeusz ``.tab`` / ``.tab.gz`` dictionaries."""

    file_suffix = ".tab.gz"
    chunk_divisor = 2

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_tab``."""
        return parse_tab

    @staticmethod
    def parse_entry(parts: list[str]) -> Entry:
        """Normalize a single native Morfeusz data row."""
        form, lemma, tag, names, quals = (
            *(part.strip() for part in parts),
            "",
            "",
            "",
        )[:5]
        base, _, homonym = lemma.partition(":")
        category = "" if names == COMMON_NAME else names
        qualifiers = quals.replace(",", "|")
        return Entry(
            form,
            base,
            tag,
            category,
            qualifiers,
            inflection=((parts[1].split(":", 1)[0],), tab_meta(parts), tag),
            homonym=homonym,
            # Only where normalizing lost something: ``nazwa_pospolita``
            # is not the same as no category, ``a,b`` not as ``a|b``.
            source_category=names if names != category else "",
            source_qualifiers=quals if quals != qualifiers else "",
        )

    @staticmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Read entries from a Morfeusz tab dictionary."""
        yield from map(TabReader.parse_entry, iter_tab_rows(lines_iter))

    @override
    def read(self) -> Iterator[Entry]:
        """Yield Morfeusz entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)


class SgjpReader(TabReader):
    """Reader for the SGJP inflectional dictionary."""

    source_id = "sgjp"
    source_flag = SourceFlag.SGJP


class PolimorfReader(TabReader):
    """Reader for the PoliMorf inflectional dictionary."""

    source_id = "polimorf"
    source_flag = SourceFlag.POLIMORF
