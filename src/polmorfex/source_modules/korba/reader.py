"""Reader for the KORBA Baroque Polish TEI corpus."""

import zipfile
from typing import TYPE_CHECKING, override

from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers.base import Entry, Parser
from polmorfex.readers.lexical.source_input_reader import SourceInputReader
from polmorfex.source_modules.korba.parsers import parse_korba, parse_korba_xml

if TYPE_CHECKING:
    from collections.abc import Iterator


class KorbaReader(SourceInputReader):
    """Reader for the KORBA Baroque Polish TEI corpus."""

    source_id = "korba"
    source_flag = SourceFlag.KORBA
    file_suffix = ".zip"
    chunk_divisor = 1

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_korba``."""
        return parse_korba

    @override
    def read(self) -> Iterator[Entry]:
        """Yield KORBA TEI entries from the assigned zip members."""
        with zipfile.ZipFile(self.source_input.path) as archive:
            for member in self.source_input.members or ():
                for form, lemmas, meta, tag in parse_korba_xml(
                    archive.read(member)
                ):
                    yield Entry(
                        form,
                        lemmas[0],
                        tag,
                        token=True,
                        inflection=(tuple(lemmas), meta, tag),
                    )
