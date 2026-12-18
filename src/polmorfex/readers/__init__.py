"""Per-source reader classes built on the ``Reader`` base class."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import (
    Entry,
    EntryReader,
    InflectionMeta,
    Parser,
    Reader,
    Record,
    RichRecord,
    SlangDictionaryReader,
    coarse_pos,
    declared_files,
    json_values,
    lines,
    split_byte_ranges,
)
from polmorfex.readers.lexical import (
    BanPlVulgarismsReader,
    CcplReader,
    ItEnglishBorrowingsReader,
    KaikkiEnWiktionaryReader,
    KaikkiPlWiktionaryReader,
    KaikkiReader,
    KlauzeDogNamesReader,
    KorbaReader,
    MorphyNetReader,
    Nkjp1mReader,
    ObserwatoriumUwReader,
    OjikmSlownikReader,
    PlWordNetReader,
    PolimorfReader,
    PolishWfnReader,
    SgjpReader,
    SourceInput,
    SourceInputReader,
    TabReader,
    UnisegmentsMetamorphosisReader,
    WiktionaryAffixReader,
    WiktionaryPrefixesReader,
    WiktionarySuffixesReader,
    ZabawaEnglishLoansReader,
    find_inputs,
    parse_korba,
    parse_korba_rich,
    parse_korba_xml,
    parse_metamorphosis,
    parse_metamorphosis_rich,
    parse_morphynet,
    parse_nkjp,
    parse_nkjp_rich,
    parse_tab,
    parse_tab_annotated,
    parse_tab_rich,
)
from polmorfex.readers.texts import (
    MTG_ENTRY,
    BanPlReader,
    EightTagsReader,
    MtgSociolectWojcikReader,
    OjikmKorpusReader,
    PolishYouthSlangReader,
    PsychatogMtgSlangReader,
    SlanguPlReader,
)
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from pathlib import Path

# Ordered with slow single-file sources first so workers stay balanced.
READERS: tuple[type[Reader], ...] = (
    KaikkiPlWiktionaryReader,
    KaikkiEnWiktionaryReader,
    PlWordNetReader,
    ZabawaEnglishLoansReader,
    ItEnglishBorrowingsReader,
    WiktionaryPrefixesReader,
    WiktionarySuffixesReader,
    OjikmSlownikReader,
    SlanguPlReader,
    ObserwatoriumUwReader,
    OjikmKorpusReader,
    KlauzeDogNamesReader,
    PsychatogMtgSlangReader,
    MtgSociolectWojcikReader,
    BanPlReader,
    EightTagsReader,
    PolishYouthSlangReader,
    BanPlVulgarismsReader,
    CcplReader,
    MorphyNetReader,
    UnisegmentsMetamorphosisReader,
    SgjpReader,
    PolimorfReader,
    Nkjp1mReader,
    KorbaReader,
    PolishWfnReader,
)

READERS_BY_ID: dict[str, type[Reader]] = {
    reader_cls.source_id: reader_cls for reader_cls in READERS
}


def get_reader(source_id: str) -> type[Reader]:
    """Return the ``Reader`` subclass registered for ``source_id``."""
    try:
        return READERS_BY_ID[source_id]
    except KeyError as exc:
        msg = f"No reader registered for source '{source_id}'"
        raise KeyError(msg) from exc


def reader_inputs(
    sources_dir: Path,
    downloads_dir: Path,
    workers: int,
    source_ids: frozenset[str] | None = None,
) -> list[tuple[str, Reader]]:
    """Build ``(source_id, reader)`` pairs for all present manifests."""
    inputs: list[tuple[str, Reader]] = []
    for reader_cls in READERS:
        if source_ids is not None and reader_cls.source_id not in source_ids:
            continue
        if not any(sources_dir.glob(f"*/{reader_cls.source_id}/SOURCE.yaml")):
            continue
        manifest = find_manifest(sources_dir, reader_cls.source_id)
        inputs.extend(
            (reader_cls.source_id, reader)
            for reader in reader_cls.from_manifest(
                manifest, downloads_dir, workers
            )
        )
    return inputs


__all__ = [
    "MTG_ENTRY",
    "READERS",
    "READERS_BY_ID",
    "BanPlReader",
    "BanPlVulgarismsReader",
    "CcplReader",
    "EightTagsReader",
    "Entry",
    "EntryReader",
    "InflectionMeta",
    "ItEnglishBorrowingsReader",
    "KaikkiEnWiktionaryReader",
    "KaikkiPlWiktionaryReader",
    "KaikkiReader",
    "KlauzeDogNamesReader",
    "KorbaReader",
    "MorphyNetReader",
    "MtgSociolectWojcikReader",
    "Nkjp1mReader",
    "ObserwatoriumUwReader",
    "OjikmKorpusReader",
    "OjikmSlownikReader",
    "Parser",
    "PlWordNetReader",
    "PolimorfReader",
    "PolishWfnReader",
    "PolishYouthSlangReader",
    "PsychatogMtgSlangReader",
    "Reader",
    "Record",
    "RichRecord",
    "SgjpReader",
    "SlangDictionaryReader",
    "SlanguPlReader",
    "SourceInput",
    "SourceInputReader",
    "TabReader",
    "UnisegmentsMetamorphosisReader",
    "WiktionaryAffixReader",
    "WiktionaryPrefixesReader",
    "WiktionarySuffixesReader",
    "ZabawaEnglishLoansReader",
    "coarse_pos",
    "declared_files",
    "find_inputs",
    "get_reader",
    "json_values",
    "lines",
    "parse_korba",
    "parse_korba_rich",
    "parse_korba_xml",
    "parse_metamorphosis",
    "parse_metamorphosis_rich",
    "parse_morphynet",
    "parse_nkjp",
    "parse_nkjp_rich",
    "parse_tab",
    "parse_tab_annotated",
    "parse_tab_rich",
    "reader_inputs",
    "split_byte_ranges",
]
