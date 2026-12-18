"""Reader classes for sources under ``data/sources/texts/``."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.core.word_readers import (
    Entry,
    ban_pl,
    mtg_thesis,
    ojikm_corpus,
    sentences,
    slang_dictionary,
    wordpress_page,
    youth_slang,
)
from polmorfex.readers.base import Reader

if TYPE_CHECKING:
    from collections.abc import Iterator


class SlanguPlReader(Reader):
    """Reader for the Slangu.pl slang dictionary snapshot."""

    source_id = "slangu_pl"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield slang headwords from Slangu.pl JSONL."""
        return slang_dictionary(self.paths)


class OjikmKorpusReader(Reader):
    """Reader for the OJiKM youth slang quotation corpus."""

    source_id = "ojikm_korpus"
    files: ClassVar[tuple[str, ...]] = ("units.jsonl",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield running tokens from OJiKM quotation contexts."""
        return ojikm_corpus(self.paths)


class PsychatogMtgSlangReader(Reader):
    """Reader for the Psychatog.pl Magic: the Gathering slang page."""

    source_id = "psychatog_mtg_slang"
    files: ClassVar[tuple[str, ...]] = ("page.json",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield tokens from rendered WordPress HTML."""
        return wordpress_page(self.paths)


class MtgSociolectWojcikReader(Reader):
    """Reader for A. Wójcik's MtG sociolect dictionary thesis."""

    source_id = "mtg_sociolect_wojcik"
    files: ClassVar[tuple[str, ...]] = ("slownik.txt",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield tokens from the dictionary section of the thesis."""
        return mtg_thesis(self.paths)


class BanPlReader(Reader):
    """Reader for the password-protected BAN-PL corpus archive."""

    source_id = "ban_pl"
    files: ClassVar[tuple[str, ...]] = ("BAN-PL_2.zip",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield tokens from BAN-PL posts."""
        return ban_pl(self.paths)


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
        return sentences(self.paths)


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
        return youth_slang(self.paths)
