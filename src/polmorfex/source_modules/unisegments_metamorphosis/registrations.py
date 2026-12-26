"""Registrations of the ``unisegments_metamorphosis`` source."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.item_deferral import ITEM_DEFERRAL_SPECS
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.raw_sources.hooks import TABULAR_RULES, TabularRules
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS,
    SINGLETON_LISTS,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.unisegments_cleanup import UD_FEATURES
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.source_modules.unisegments_metamorphosis.adapter import (
    unisegments,
)
from polmorfex.source_modules.unisegments_metamorphosis.broken_items import (
    BROKEN_ITEMS,
)
from polmorfex.source_modules.unisegments_metamorphosis.constants import (
    UNISEGMENTS_COLUMNS,
)

SPECS_BY_ID.register(
    "unisegments_metamorphosis",
    SourceSpec.of("unisegments_metamorphosis"),
)

SAMPLE_FIELDS.register(
    "unisegments_metamorphosis",
    ("form",),
)

LIFTS.register(
    "unisegments_metamorphosis",
    Lift(
        lists={"annotation_json.segmentation": ("span",)},
        objects={"annotation_json": ("UD_feats", "segmentation")},
        escaped=frozenset({"annotation_json"}),
        skip={"annotation_json": ("PPM", "annot_name")},
        features={"annotation_json.UD_feats": UD_FEATURES},
    ),
)

ADAPTERS.register(
    "unisegments_metamorphosis",
    partial(Row.adapt, adapter=unisegments),
)

HEADERLESS.register(
    "unisegments_metamorphosis",
    UNISEGMENTS_COLUMNS,
)

SINGLETON_LISTS.register(
    "unisegments_metamorphosis",
    tuple(f"annotation_json.UD_feats.{feat}" for feat in UD_FEATURES),
)

CONSTANT_COLUMNS.register(
    "unisegments_metamorphosis",
    {"dataset": "unisegments_metamorphosis"},
)

ITEM_DEFERRAL_SPECS.register(
    "unisegments_metamorphosis",
    BROKEN_ITEMS,
)

SOURCE_READERS.register(
    "unisegments_metamorphosis",
    partial(RawSource.native_words, fields=("form",)),
)

TABULAR_RULES.register(
    "unisegments_metamorphosis", TabularRules(annotated=True)
)
