"""Leave out the rows that follow from other rows of the same table.

A family of rules makes rows out of base rows: the tag of a base row
gives the tags of its derived rows and what to put around its form,
and the other cells are the same. Stage 00b does not write a source row
that the rules make; reading makes it again, after its base row. The
rules are written to ``SUMMARY.yaml``, so reading needs nothing else.

The rules need not hold everywhere. A derived row the source does not
have is an exception, listed in a table by its base row and tag. A
source row that no base row gives stays in the table. A ``strict``
family allows neither: the export stops.

Re-exports the public API of the
:mod:`polmorfex.pipeline.derived_rows` package.
"""

from polmorfex.pipeline.derived_rows.constants import (
    DERIVED_ROWS_KEY,
    EXCEPTIONS_COLUMNS,
    EXCEPTIONS_FILE_KEY,
    EXCEPTIONS_TABLE,
)
from polmorfex.pipeline.derived_rows.dataclasses import (
    DerivedFamily,
    DerivedRowsSpec,
    FamilyStats,
)
from polmorfex.pipeline.derived_rows.functions import (
    derived_rows_for,
    scattered_lines,
)
from polmorfex.pipeline.derived_rows.named_tuples import (
    BaseRule,
    DerivedRow,
    KeptRow,
)
from polmorfex.pipeline.derived_rows.registry import DERIVED_ROWS
from polmorfex.pipeline.derived_rows.row_folder import RowFolder
from polmorfex.pipeline.derived_rows.tag_rules import TagRules

__all__ = [
    "DERIVED_ROWS",
    "DERIVED_ROWS_KEY",
    "EXCEPTIONS_COLUMNS",
    "EXCEPTIONS_FILE_KEY",
    "EXCEPTIONS_TABLE",
    "BaseRule",
    "DerivedFamily",
    "DerivedRow",
    "DerivedRowsSpec",
    "FamilyStats",
    "KeptRow",
    "RowFolder",
    "TagRules",
    "derived_rows_for",
    "scattered_lines",
]
