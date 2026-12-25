"""Constants shared by the Morfeusz-tabular sources (SGJP, PoliMorf)."""

# Native table schema shared by the raw_sources export, the Stage
# 00c word adapters and the lexical readers.
MORFEUSZ_COLUMNS = ("form", "lemma", "tag", "name_category", "qualifier")

# Column indices of the Morfeusz rows, derived from the canonical
# schema so the row order is defined in a single place.
TAB_TAG_COL = MORFEUSZ_COLUMNS.index("tag")
TAB_SEMANTIC_COL = MORFEUSZ_COLUMNS.index("name_category")
TAB_QUALIFIER_COL = MORFEUSZ_COLUMNS.index("qualifier")

__all__ = [
    "MORFEUSZ_COLUMNS",
    "TAB_QUALIFIER_COL",
    "TAB_SEMANTIC_COL",
    "TAB_TAG_COL",
]
