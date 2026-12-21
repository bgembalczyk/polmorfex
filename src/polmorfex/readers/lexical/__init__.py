"""Reader classes and parsers for ``data/sources/lexical/`` sources."""

from polmorfex.readers.lexical.ban_pl_vulgarisms_reader import (
    BanPlVulgarismsReader,
)
from polmorfex.readers.lexical.ccpl_reader import CcplReader
from polmorfex.readers.lexical.constants import (
    CROSS_REFERENCE,
    KAIKKI_AFFIXED,
    KAIKKI_BORROWED,
    KAIKKI_INFLECTION,
    KAIKKI_LISTS,
    KAIKKI_NOT_FORMS,
    KAIKKI_POS,
    KAIKKI_QUALIFIERS,
    KAIKKI_SKIPPED,
    KAIKKI_WORD_LISTS,
    KORBA_MORPH_SUFFIX,
    PL_LISTS,
    PLWN_DC_DESCRIPTION,
    PLWN_DC_TYPE,
    PLWN_HYPERNYM,
    PLWN_OTHER_FAMILY,
    PLWN_POS,
    PLWN_SENSE_RELATIONS,
    PLWN_SKIP,
    PLWN_SYMMETRIC,
    TEI_NS,
    UPOS,
    UW_LINKS,
    UW_ORIGINS,
    WFN_MEMBER,
    WFN_PARENT,
)
from polmorfex.readers.lexical.functions import (
    affix_kind,
    ccl_document,
    ccl_token,
    dog_name_entries,
    etymology,
    it_borrowing_entries,
    kaikki_entries,
    kaikki_entry,
    kaikki_links,
    loan_entries,
    plwn_hypernym_links,
    plwn_links,
    plwn_sense_relation,
    qualifiers,
    uw_entries,
    uw_links,
    wiktionary_affix_entries,
)
from polmorfex.readers.lexical.it_english_borrowings_reader import (
    ItEnglishBorrowingsReader,
)
from polmorfex.readers.lexical.kaikki_reader import (
    KaikkiEnWiktionaryReader,
    KaikkiPlWiktionaryReader,
    KaikkiReader,
)
from polmorfex.readers.lexical.klauze_dog_names_reader import (
    KlauzeDogNamesReader,
)
from polmorfex.readers.lexical.korba_reader import KorbaReader
from polmorfex.readers.lexical.morphynet_reader import MorphyNetReader
from polmorfex.readers.lexical.nkjp1m_reader import Nkjp1mReader
from polmorfex.readers.lexical.observatorium_uw_reader import (
    ObserwatoriumUwReader,
)
from polmorfex.readers.lexical.ojikm_slownik_reader import OjikmSlownikReader
from polmorfex.readers.lexical.parsers import (
    RICH_PARSERS,
    collect_korba_msds,
    korba_segment_record,
    parse_korba,
    parse_korba_disamb,
    parse_korba_rich,
    parse_korba_xml,
    parse_metamorphosis,
    parse_metamorphosis_rich,
    parse_morphynet,
    parse_nkjp,
    parse_nkjp_rich,
    parse_tab,
    parse_tab_rich,
    unisegments_pos,
)
from polmorfex.readers.lexical.plwordnet_reader import PlWordNetReader
from polmorfex.readers.lexical.polish_wfn_reader import PolishWfnReader
from polmorfex.readers.lexical.source_input import (
    SourceInput,
    split_input,
    split_zip_members,
)
from polmorfex.readers.lexical.source_input_reader import SourceInputReader
from polmorfex.readers.lexical.tab_reader import (
    PolimorfReader,
    SgjpReader,
    TabReader,
)
from polmorfex.readers.lexical.unisegments_metamorphosis_reader import (
    UnisegmentsMetamorphosisReader,
)
from polmorfex.readers.lexical.wiktionary_affix_reader import (
    WiktionaryAffixReader,
    WiktionaryPrefixesReader,
    WiktionarySuffixesReader,
)
from polmorfex.readers.lexical.zabawa_english_loans_reader import (
    ZabawaEnglishLoansReader,
)

__all__ = [
    "CROSS_REFERENCE",
    "KAIKKI_AFFIXED",
    "KAIKKI_BORROWED",
    "KAIKKI_INFLECTION",
    "KAIKKI_LISTS",
    "KAIKKI_NOT_FORMS",
    "KAIKKI_POS",
    "KAIKKI_QUALIFIERS",
    "KAIKKI_SKIPPED",
    "KAIKKI_WORD_LISTS",
    "KORBA_MORPH_SUFFIX",
    "PLWN_DC_DESCRIPTION",
    "PLWN_DC_TYPE",
    "PLWN_HYPERNYM",
    "PLWN_OTHER_FAMILY",
    "PLWN_POS",
    "PLWN_SENSE_RELATIONS",
    "PLWN_SKIP",
    "PLWN_SYMMETRIC",
    "PL_LISTS",
    "RICH_PARSERS",
    "TEI_NS",
    "UPOS",
    "UW_LINKS",
    "UW_ORIGINS",
    "WFN_MEMBER",
    "WFN_PARENT",
    "BanPlVulgarismsReader",
    "CcplReader",
    "ItEnglishBorrowingsReader",
    "KaikkiEnWiktionaryReader",
    "KaikkiPlWiktionaryReader",
    "KaikkiReader",
    "KlauzeDogNamesReader",
    "KorbaReader",
    "MorphyNetReader",
    "Nkjp1mReader",
    "ObserwatoriumUwReader",
    "OjikmSlownikReader",
    "PlWordNetReader",
    "PolimorfReader",
    "PolishWfnReader",
    "SgjpReader",
    "SourceInput",
    "SourceInputReader",
    "TabReader",
    "UnisegmentsMetamorphosisReader",
    "WiktionaryAffixReader",
    "WiktionaryPrefixesReader",
    "WiktionarySuffixesReader",
    "ZabawaEnglishLoansReader",
    "affix_kind",
    "ccl_document",
    "ccl_token",
    "collect_korba_msds",
    "dog_name_entries",
    "etymology",
    "it_borrowing_entries",
    "kaikki_entries",
    "kaikki_entry",
    "kaikki_links",
    "korba_segment_record",
    "loan_entries",
    "parse_korba",
    "parse_korba_disamb",
    "parse_korba_rich",
    "parse_korba_xml",
    "parse_metamorphosis",
    "parse_metamorphosis_rich",
    "parse_morphynet",
    "parse_nkjp",
    "parse_nkjp_rich",
    "parse_tab",
    "parse_tab_rich",
    "plwn_hypernym_links",
    "plwn_links",
    "plwn_sense_relation",
    "qualifiers",
    "split_input",
    "split_zip_members",
    "unisegments_pos",
    "uw_entries",
    "uw_links",
    "wiktionary_affix_entries",
]
