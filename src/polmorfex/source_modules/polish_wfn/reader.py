"""Reader for the Polish Word-Formation Network."""

import io
import zipfile
from typing import TYPE_CHECKING, override

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.polish_wfn.constants import WFN_MEMBER, WFN_PARENT
from polmorfex.readers.base import Entry, Reader

if TYPE_CHECKING:
    from collections.abc import Iterator


class PolishWfnReader(Reader):
    """Reader for the Polish Word-Formation Network."""

    source_id = "polish_wfn"
    file_suffix = ".zip"

    @override
    def read(self) -> Iterator[Entry]:
        """Yield words and derivation parent links from Polish WFN."""
        path = self.paths[0]
        with zipfile.ZipFile(path) as archive, archive.open(WFN_MEMBER) as raw:
            rows = [
                split_tsv_line(line)
                for line in io.TextIOWrapper(raw, encoding="utf-8")
            ]
        # A row names its parent by the node number of the first column.
        words = {row[0]: row[1] for row in rows if len(row) > 1}
        for row in rows:
            if row == [""]:
                continue
            if len(row) != WFN_PARENT + 1:
                msg = f"Malformed row in {path}"
                raise ValueError(msg)
            parent_id = row[WFN_PARENT]
            links = (
                ((row[1], words[parent_id], "derivation"),)
                if parent_id
                else ()
            )
            yield Entry(row[1], links=links)
