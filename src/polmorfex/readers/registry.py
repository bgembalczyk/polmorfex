"""Registry mapping source ids to ``Reader`` subclasses."""

from typing import TYPE_CHECKING

from polmorfex.readers.lexical import (
    BanPlVulgarismsReader,
    CcplReader,
    ItEnglishBorrowingsReader,
    KaikkiEnWiktionaryReader,
    KaikkiPlWiktionaryReader,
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
    UnisegmentsMetamorphosisReader,
    WiktionaryPrefixesReader,
    WiktionarySuffixesReader,
    ZabawaEnglishLoansReader,
)
from polmorfex.readers.texts import (
    BanPlReader,
    EightTagsReader,
    MtgSociolectWojcikReader,
    OjikmKorpusReader,
    PolishYouthSlangReader,
    PsychatogMtgSlangReader,
    SlanguPlReader,
)

if TYPE_CHECKING:
    from polmorfex.readers.base import Reader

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
