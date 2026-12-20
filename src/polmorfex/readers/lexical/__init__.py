"""Reader classes and parsers for ``data/sources/lexical/`` sources."""

from polmorfex.readers.lexical.ban_pl_vulgarisms_reader import (
    BanPlVulgarismsReader,
)
from polmorfex.readers.lexical.ccpl_reader import CcplReader
from polmorfex.readers.lexical.constants import (
    PLWN_HYPERNYM,
    PLWN_POS,
    PLWN_SKIP,
    TEI_NS,
    WFN_MEMBER,
)
from polmorfex.readers.lexical.functions import (
    ccl_token,
    dog_name_entries,
    it_borrowing_entries,
    kaikki_entries,
    loan_entries,
    plwn_hypernym_links,
    plwn_links,
    plwn_sense_relation,
    uw_entries,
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
    korba_segment_record,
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
    unisegments_pos,
)
from polmorfex.readers.lexical.plwordnet_reader import PlWordNetReader
from polmorfex.readers.lexical.polish_wfn_reader import PolishWfnReader
from polmorfex.readers.lexical.source_input import (
    SourceInput,
    find_inputs,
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
    "PLWN_HYPERNYM",
    "PLWN_POS",
    "PLWN_SKIP",
    "TEI_NS",
    "WFN_MEMBER",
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
    "ccl_token",
    "dog_name_entries",
    "find_inputs",
    "it_borrowing_entries",
    "kaikki_entries",
    "korba_segment_record",
    "loan_entries",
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
    "plwn_hypernym_links",
    "plwn_links",
    "plwn_sense_relation",
    "unisegments_pos",
    "uw_entries",
    "wiktionary_affix_entries",
]
