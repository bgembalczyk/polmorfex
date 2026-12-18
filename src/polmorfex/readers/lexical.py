"""Reader classes for sources under ``data/sources/lexical/``."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.core.readers import (
    Parser,
    parse_korba,
    parse_metamorphosis,
    parse_morphynet,
    parse_nkjp,
    parse_tab,
)
from polmorfex.core.source_flags import SourceFlag
from polmorfex.core.word_readers import (
    PL_LISTS,
    Entry,
    affix_examples,
    ccpl,
    dog_names,
    it_borrowings,
    kaikki,
    plwordnet,
    slang_dictionary,
    uw,
    vulgarisms,
    wfn,
    zabawa,
)
from polmorfex.readers.base import Reader, SourceInputReader

if TYPE_CHECKING:
    from collections.abc import Iterator


class KaikkiReader(Reader):
    """Shared base for Kaikki Wiktionary JSONL editions."""

    form_source: ClassVar[str | None] = None
    lists: ClassVar[tuple[str, ...]] = ()

    @override
    def read(self) -> Iterator[Entry]:
        """Yield entries parsed from a Kaikki Wiktionary dump."""
        return kaikki(self.paths, self.form_source, self.lists)


class KaikkiPlWiktionaryReader(KaikkiReader):
    """Reader for Polish Wiktionary (Kaikki extract)."""

    source_id = "kaikki_plwiktionary"
    files: ClassVar[tuple[str, ...]] = ("plwiktionary-pl.jsonl.gz",)
    form_source: ClassVar[str | None] = "declension"
    lists: ClassVar[tuple[str, ...]] = PL_LISTS


class KaikkiEnWiktionaryReader(KaikkiReader):
    """Reader for Polish entries in English Wiktionary (Kaikki)."""

    source_id = "kaikki_enwiktionary"
    files: ClassVar[tuple[str, ...]] = ("enwiktionary-pl.jsonl.gz",)
    lists: ClassVar[tuple[str, ...]] = (*PL_LISTS, "derived", "alt_of")


class PlWordNetReader(Reader):
    """Reader for plWordNet 5.0 (Słowosieć) WN-LMF XML."""

    source_id = "plwordnet"
    files: ClassVar[tuple[str, ...]] = (
        "plwordnet-5.0-wn-lmf-1.4.1-2026-10-28.xml.gz",
    )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield single-word lemmas and relations from plWordNet."""
        return plwordnet(self.paths)


class ZabawaEnglishLoansReader(Reader):
    """Reader for M. Zabawa's English lexical loans table."""

    source_id = "zabawa_english_loans"
    files: ClassVar[tuple[str, ...]] = ("loans.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield English loanwords from ``loans.tsv``."""
        return zabawa(self.paths)


class ItEnglishBorrowingsReader(Reader):
    """Reader for English-to-Polish IT borrowings."""

    source_id = "it_english_borrowings"
    files: ClassVar[tuple[str, ...]] = ("borrowings.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield IT loanwords and Polish equivalents."""
        return it_borrowings(self.paths)


class WiktionaryAffixReader(Reader):
    """Shared base for Wiktionary prefix and suffix example tables."""

    affix_kind_name: ClassVar[str]

    @override
    def read(self) -> Iterator[Entry]:
        """Yield example words annotated with their affix."""
        return affix_examples(self.affix_kind_name, self.paths)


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


class OjikmSlownikReader(Reader):
    """Reader for the OJiKM youth slang dictionary."""

    source_id = "ojikm_slownik"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield slang headwords from OJiKM dictionary JSONL."""
        return slang_dictionary(self.paths)


class ObserwatoriumUwReader(Reader):
    """Reader for the UW Observatory of Polish Neologisms."""

    source_id = "obserwatorium_uw"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield neologisms, origins and links from OJ UW JSONL."""
        return uw(self.paths)


class KlauzeDogNamesReader(Reader):
    """Reader for M. Klauze's informal dog breed names."""

    source_id = "klauze_dog_names"
    files: ClassVar[tuple[str, ...]] = ("names.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield dog breed slang names with suffix derivations."""
        return dog_names(self.paths)


class BanPlVulgarismsReader(Reader):
    """Reader for the BAN-PL Polish vulgarisms list."""

    source_id = "ban_pl_vulgarisms"
    files: ClassVar[tuple[str, ...]] = ("polish_vulgarisms.txt",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield vulgar word forms."""
        return vulgarisms(self.paths)


class CcplReader(Reader):
    """Reader for the Corpus of the Colloquial Polish Language."""

    source_id = "ccpl"
    # The newer release first.
    files: ClassVar[tuple[str, ...]] = ("CCPL_rev_2.zip", "ccpl-3.05.zip")

    @override
    def read(self) -> Iterator[Entry]:
        """Yield deduplicated CCL XML tokens from CCPL archives."""
        return ccpl(self.paths)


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


class SgjpReader(SourceInputReader):
    """Reader for the SGJP inflectional dictionary."""

    source_id = "sgjp"
    source_flag = SourceFlag.SGJP
    file_suffix = ".tab.gz"
    chunk_divisor = 2

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_tab``."""
        return parse_tab


class PolimorfReader(SourceInputReader):
    """Reader for the PoliMorf inflectional dictionary."""

    source_id = "polimorf"
    source_flag = SourceFlag.POLIMORF
    file_suffix = ".tab.gz"
    chunk_divisor = 2

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_tab``."""
        return parse_tab


class Nkjp1mReader(SourceInputReader):
    """Reader for the NKJP1M manually annotated corpus."""

    source_id = "nkjp1m"
    source_flag = SourceFlag.NKJP1M
    file_suffix = ".jsonl.gz"
    chunk_divisor = 4

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_nkjp``."""
        return parse_nkjp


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


class PolishWfnReader(Reader):
    """Reader for the Polish Word-Formation Network."""

    source_id = "polish_wfn"
    file_suffix = ".zip"

    @override
    def read(self) -> Iterator[Entry]:
        """Yield words and derivation parent links from Polish WFN."""
        return wfn(self.paths[0])
