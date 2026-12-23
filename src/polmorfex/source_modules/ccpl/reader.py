"""Reader for the Corpus of the Colloquial Polish Language."""

import zipfile
from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base import Entry, Reader
from polmorfex.source_modules.ccpl.functions import ccl_document

if TYPE_CHECKING:
    from collections.abc import Iterator


class CcplReader(Reader):
    """Reader for the Corpus of the Colloquial Polish Language."""

    source_id = "ccpl"
    # The newer release first.
    files: ClassVar[tuple[str, ...]] = ("CCPL_rev_2.zip", "ccpl-3.05.zip")

    @override
    def read(self) -> Iterator[Entry]:
        """Yield the CCL XML tokens of the CCPL archives."""
        for path in self.paths:
            with zipfile.ZipFile(path) as archive:
                for member in archive.namelist():
                    document = member.rsplit("/", 1)[-1]
                    if not document.endswith(
                        ".ann.xml"
                    ) or document.startswith("._"):
                        continue
                    yield from ccl_document(archive.read(member))
