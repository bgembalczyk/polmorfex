"""Shared constants for pipeline run manifests."""

from pathlib import Path

from polmorfex.core.source_flags import Capability, sources_with
from polmorfex.pipeline.constants import STAGES

SCHEMA_VERSION = 1
AFFIX_SOURCES = sources_with(Capability.AFFIX_LISTS)
# ``run_manifest`` is a package, so the tree root sits two levels up.
PACKAGE = Path(__file__).resolve().parents[2]
# Shared code plus the modules imported by each stage, keyed by stage.
_GROUP_FILES: dict[str, tuple[str, ...]] = {
    "00a": (
        "raw_sources",
        "sample_words.py",
        "ccpl_table",
        "token_rows",
    ),
    "00b": (
        "source_words",
        "word_extraction",
        "ccpl_table",
        "lifted_tables",
        "sample_words.py",
        "singleton_lists.py",
        "token_rows",
    ),
    "00c": (
        "parsed_sources",
        "ccpl_table",
        "parsed_parquet",
        "nested_columns.py",
        "normalized_words",
        "word_extraction",
        "lifted_tables",
        "singleton_lists.py",
        "token_rows",
    ),
    "01": (
        "words",
        "parsed_sources",
        "parsed_parquet",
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
        "parsed_parquet",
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
        "parsed_parquet",
        "nested_columns.py",
    ),
}

# Derive ``CODE_GROUPS`` from the canonical ``STAGES`` so the manifest
# keys stay exactly aligned with the pipeline stage list.
_missing = [stage for stage in STAGES if stage not in _GROUP_FILES]
_extra = [stage for stage in _GROUP_FILES if stage not in STAGES]
if _missing or _extra:
    msg = (
        "CODE_GROUPS out of sync with STAGES: "
        f"missing={_missing}, extra={_extra}"
    )
    raise ValueError(msg)
CODE_GROUPS = {stage: _GROUP_FILES[stage] for stage in STAGES}
