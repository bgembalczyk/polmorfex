"""Reader for the password-protected BAN-PL corpus archive."""

import csv
import io
import zipfile
from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base.reader import Reader
from polmorfex.source_modules._families.token_corpora.adapter import tokens

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base.entry import Entry


class BanPlReader(Reader):
    """Reader for the password-protected BAN-PL corpus archive."""

    source_id = "ban_pl"
    files: ClassVar[tuple[str, ...]] = ("BAN-PL_2.zip",)

    @override
    def read(self) -> Iterator[Entry]:
        """Read posts; upstream puts the archive password in README.

        It is meant to stop scrapers, so it is kept out of this
        repository: put it in ``password.txt`` next to the archive.
        """
        key = self.paths[0].with_name("password.txt")
        if not key.is_file():
            msg = f"BAN-PL needs its archive password in {key}"
            raise FileNotFoundError(msg)
        password = key.read_text(encoding="utf-8").strip().encode()
        with (
            zipfile.ZipFile(self.paths[0]) as archive,
            archive.open("BAN-PL.csv", pwd=password) as raw,
            io.TextIOWrapper(raw, encoding="utf-8", newline="") as handle,
        ):
            for row in csv.DictReader(handle):
                yield from tokens(row["Text"])
