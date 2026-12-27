"""Constants of the ``merged_sources`` stage."""

from polmorfex.pipeline.parsed_sources.constants import (
    AFFIX_NORMALIZED_COLUMNS,
    NORMALIZED_COLUMNS,
    RELATION_NORMALIZED_COLUMNS,
)

DATASET_COLUMN = "dataset"

# Active table types merged in Stage 00d, in deterministic output order.
TABLE_TYPES: tuple[str, ...] = ("records", "affixes", "relations")

# Canonical normalized schema for each Stage 00d table type.
TABLE_SCHEMAS: dict[str, tuple[str, ...]] = {
    "records": NORMALIZED_COLUMNS,
    "affixes": AFFIX_NORMALIZED_COLUMNS,
    "relations": RELATION_NORMALIZED_COLUMNS,
}

# Primary and fallback lexical columns used as the canary sampling key.
TABLE_KEY_COLUMNS: dict[str, tuple[str, str]] = {
    "records": ("lemma", "form"),
    "affixes": ("affix", "form"),
    "relations": ("source", "target"),
}

# Non-table metadata keys skipped when walking Stage 00c SUMMARY.yaml.
SKIP_SUMMARY_KEYS: frozenset[str] = frozenset(
    {
        "deferred_file",
        "deferred_files",
        "raw_deferred_file",
        "raw_deferred_files",
        "removed_file",
        "sample_file",
    }
)

__all__ = [
    "DATASET_COLUMN",
    "SKIP_SUMMARY_KEYS",
    "TABLE_KEY_COLUMNS",
    "TABLE_SCHEMAS",
    "TABLE_TYPES",
]
