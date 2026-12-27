"""Czyszczenie i scalanie danych źródła ``obserwatorium_uw``.

Pakiet wyodrębniony z monolitu czyszczenia (SRC-10a) i przeniesiony
do pakietu źródła (SRC-10c):
stałe i kolumny w :mod:`constants`, tekst w :mod:`text`, indeks haseł w
:mod:`index`, ogniwa HTML w :mod:`html_cells`, formy w :mod:`forms`,
odsylacze w :mod:`references`, rekordy i kolumny w :mod:`records`,
lista uw_listed w :mod:`listed` oraz scalanie w :mod:`merger`.
"""

from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    HOMONYM,
    UW_JSON_COLUMNS,
    UW_KEY,
    UW_REDIRECTS_PART,
    UW_SOURCE,
    UW_TABLE_COLUMNS,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.forms import form_defect
from polmorfex.source_modules.obserwatorium_uw.cleanup.index import (
    UwIndex,
    uw_index,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.listed import (
    UwListed,
    uw_listed,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.merger import (
    UwMerger,
    uw_metadata,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.records import (
    uw_columns,
    uw_deferral,
    uw_record_row,
    uw_redirect_row,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.text import (
    split_homonym,
)

__all__ = [
    "HOMONYM",
    "UW_JSON_COLUMNS",
    "UW_KEY",
    "UW_REDIRECTS_PART",
    "UW_SOURCE",
    "UW_TABLE_COLUMNS",
    "UwIndex",
    "UwListed",
    "UwMerger",
    "form_defect",
    "split_homonym",
    "uw_columns",
    "uw_deferral",
    "uw_index",
    "uw_listed",
    "uw_metadata",
    "uw_record_row",
    "uw_redirect_row",
]
