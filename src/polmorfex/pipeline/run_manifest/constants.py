"""Shared constants for pipeline run manifests."""

from pathlib import Path

from polmorfex.core.source_flags import Capability, sources_with

SCHEMA_VERSION = 1
AFFIX_SOURCES = sources_with(Capability.AFFIX_LISTS)
# ``run_manifest`` is a package, so the tree root sits two levels up.
PACKAGE = Path(__file__).resolve().parents[2]
# Include shared code plus the actual modules imported by each stage.
CODE_GROUPS = {
    "00a": (
        "raw_sources",
        "sample_words.py",
        "ccpl_table",
        "token_rows",
    ),
    "00b": (
        "source_words.py",
        "word_extraction.py",
        "ccpl_table",
        "lifted_tables",
        "sample_words.py",
        "singleton_lists.py",
        "token_rows",
    ),
    "00c": (
        "parsed_sources",
        "ccpl_table",
        "parsed_parquet.py",
        "nested_columns.py",
        "normalized_words",
        "word_extraction.py",
        "lifted_tables",
        "singleton_lists.py",
        "token_rows",
    ),
    "01": (
        "words",
        "parsed_sources",
        "parsed_parquet.py",
        "nested_columns.py",
    ),
    "02": (
        "word_relations",
        "relations",
        "relation_partition",
        "relation_tables",
        "polish_wfn",
        "words",
        "parsed_sources",
        "parsed_parquet.py",
        "nested_columns.py",
    ),
    "03a": ("base_lemmas",),
    "03b": ("derivational_segmentation",),
    "03c": ("compound_detection",),
    "03d": ("inflectional_segmentation",),
    "04": (
        "morph_inventory",
        "morph_stats",
        "manual_segmentations",
        "parsed_parquet.py",
        "nested_columns.py",
    ),
}
