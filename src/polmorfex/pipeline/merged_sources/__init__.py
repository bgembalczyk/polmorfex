"""Merge active Stage 00c tables into one flat table per type."""

from polmorfex.pipeline.merged_sources.constants import (
    DATASET_COLUMN,
    TABLE_KEY_COLUMNS,
    TABLE_SCHEMAS,
    TABLE_TYPES,
)
from polmorfex.pipeline.merged_sources.dataclasses import MergedSourcesOptions
from polmorfex.pipeline.merged_sources.merged_sources import MergedSources

__all__ = [
    "DATASET_COLUMN",
    "TABLE_KEY_COLUMNS",
    "TABLE_SCHEMAS",
    "TABLE_TYPES",
    "MergedSources",
    "MergedSourcesOptions",
]
