"""Reader for UniSegments ``pol-Metamorphosis``."""

from typing import TYPE_CHECKING, override

from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers.base import Entry, InflectionMeta, Parser
from polmorfex.readers.lexical.source_input_reader import SourceInputReader
from polmorfex.source_modules.unisegments_metamorphosis.parsers import (
    parse_metamorphosis,
    unisegments_pos,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


class UnisegmentsMetamorphosisReader(SourceInputReader):
    """Reader for UniSegments ``pol-Metamorphosis``."""

    source_id = "unisegments_metamorphosis"
    source_flag = SourceFlag.UNISEGMENTS_METAMORPHOSIS
    file_suffix = ".useg"

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_metamorphosis``."""
        return parse_metamorphosis

    @staticmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Read segmented entries from UniSegments pol-Metamorphosis."""
        for line in lines_iter:
            form, lemmas, upos, segmentation, *_ = line.split("\t")
            group = tuple(lemmas.split("|"))
            tags = unisegments_pos(upos, len(group))
            for i, lemma in enumerate(group):
                yield Entry(
                    form,
                    lemma,
                    tags[i],
                    segmentation=segmentation.replace(" ", ""),
                    inflection=(group, int(InflectionMeta.HAS_NON_BREV), "")
                    if i == 0
                    else None,
                )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield UniSegments entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)
