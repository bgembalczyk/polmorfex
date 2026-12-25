"""Static registries for Stage 00b singleton-list unwrapping."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import (
    SourceRegistry,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.singleton_lists.dataclasses import (
        CompactSenseIndexSpec,
        DerivedPrefixSpec,
        DerivedTemplateSpec,
        ShapeConstantSpec,
    )
    from polmorfex.pipeline.singleton_lists.table_split import TableSplit

# Columns equal to the prefix of a sibling JSON string column.
DERIVED_PREFIX_COLUMNS: SourceRegistry[dict[str, DerivedPrefixSpec]] = (
    SourceRegistry(
        "DERIVED_PREFIX_COLUMNS",
        {},
    )
)

# Per-source columns derived by prepending a constant prefix to a key.
DERIVED_TEMPLATE_COLUMNS: SourceRegistry[dict[str, DerivedTemplateSpec]] = (
    SourceRegistry(
        "DERIVED_TEMPLATE_COLUMNS",
        {},
    )
)

COMPACT_SENSE_INDEX: SourceRegistry[CompactSenseIndexSpec] = SourceRegistry(
    "COMPACT_SENSE_INDEX",
    {},
)

# Columns whose nested JSON list/null shape mirrors a template column
# with a single constant leaf string; omitted from active TSV.
SHAPE_CONSTANT_COLUMNS: SourceRegistry[dict[str, ShapeConstantSpec]] = (
    SourceRegistry(
        "SHAPE_CONSTANT_COLUMNS",
        {},
    )
)


# Per-source active table split rules evaluated in order.
TABLE_SPLITS: SourceRegistry[tuple[TableSplit, ...]] = SourceRegistry(
    "TABLE_SPLITS",
    {},
)
