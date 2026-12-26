"""Columns left out of the tables of one source.

The conditions leave one value in these columns, so the tables do not
hold them: source, table file, column, stored cell.
"""

from polmorfex.core.source_registry import SourceRegistry

DROPPED_COLUMNS: SourceRegistry[dict[str, dict[str, str]]] = SourceRegistry(
    "DROPPED_COLUMNS"
)

AFFIX_DROPPED = {
    "variants": "",
    "meaning_pl": "",
    "etymology_pl": "",
    "sources": "en",
}
