"""Reader classes for sources under ``data/sources/texts/``."""

import csv
import html
import io
import re
import zipfile
from typing import TYPE_CHECKING, ClassVar, override

import pyarrow.parquet as pq

from polmorfex.readers.base import (
    Entry,
    Reader,
    SlangDictionaryReader,
    json_values,
    slang_headword,
    tokens,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

# The first line of the dictionary: a headword and its definition.
MTG_ENTRY = re.compile(r"^\S+ (?:\(wym[^)]*\) )?\u2018", re.MULTILINE)
# Etymons ``<ang. ...>`` and pronunciations ``(wym. ...)``.
MTG_METADATA = re.compile(r"<[^<>]*>|\(wym\.[^()]*\)")


class SlanguPlReader(SlangDictionaryReader):
    """Reader for the Slangu.pl slang dictionary snapshot."""

    source_id = "slangu_pl"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)


class OjikmKorpusReader(Reader):
    """Reader for the OJiKM youth slang quotation corpus."""

    source_id = "ojikm_korpus"
    files: ClassVar[tuple[str, ...]] = ("units.jsonl",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield running tokens from OJiKM quotation contexts."""
        for unit in json_values(self.paths[0]):
            yield from tokens(unit["context"])


def wordpress_tokens(body: str) -> Iterator[Entry]:
    """Tokenize rendered WordPress HTML, preserving inline fragments."""
    body = re.sub(r"</?(?:a|em|i|span|strong)\b[^>]*>", "", body)
    yield from tokens(html.unescape(re.sub(r"<[^>]+>", " ", body)))


class PsychatogMtgSlangReader(Reader):
    """Reader for the Psychatog.pl Magic: the Gathering slang page."""

    source_id = "psychatog_mtg_slang"
    files: ClassVar[tuple[str, ...]] = ("page.json",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield tokens from rendered WordPress HTML."""
        for page in json_values(self.paths[0]):
            yield from wordpress_tokens(page["content"]["rendered"])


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


class EightTagsReader(Reader):
    """Reader for the 8TAGS Polish news sentence dataset."""

    source_id = "8tags"
    files: ClassVar[tuple[str, ...]] = (
        "train.jsonl",
        "validation.jsonl",
        "test.jsonl",
    )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield tokens from all 8TAGS splits."""
        for path in self.paths:
            for row in json_values(path):
                yield from tokens(row["sentence"])


class PolishYouthSlangReader(Reader):
    """Reader for the Polish Youth Slang Classification dataset."""

    source_id = "polish_youth_slang_classification"
    files: ClassVar[tuple[str, ...]] = (
        "train.parquet",
        "validation.parquet",
        "test.parquet",
    )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield slang headwords and running tokens from Parquet."""
        for path in self.paths:
            table = pq.read_table(path, columns=["słowo slangowe", "tekst"])
            for row in table.to_pylist():
                yield from slang_headword(row["słowo slangowe"] or "")
                yield from tokens(row["tekst"] or "")
