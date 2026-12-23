"""Reader for Polish derivational MorphyNet."""

from typing import TYPE_CHECKING, override

from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers.base import Entry, Parser
from polmorfex.readers.lexical.source_input_reader import SourceInputReader
from polmorfex.source_modules.morphynet.parsers import parse_morphynet

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


class MorphyNetReader(SourceInputReader):
    """Reader for Polish derivational MorphyNet."""

    source_id = "morphynet"
    source_flag = SourceFlag.MORPHYNET
    file_suffix = ".tsv"

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_morphynet``."""
        return parse_morphynet

    @staticmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Read base and derived entries from MorphyNet TSV rows."""
        for line in lines_iter:
            base, word, base_pos, word_pos, affix, affix_type = line.split(
                "\t"
            )
            yield Entry(base, base, base_pos)
            yield Entry(
                word,
                word,
                word_pos,
                affix=f"{affix}:{affix_type}",
                links=((word, base, "derivation"),),
                base_pos=base_pos,
            )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield MorphyNet entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)
