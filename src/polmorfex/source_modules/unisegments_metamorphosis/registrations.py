"""Registrations of the ``unisegments_metamorphosis`` source."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.item_deferral import ITEM_DEFERRAL_SPECS
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.listed_deferral import (
    LISTED_CONDITIONS,
    Condition,
)
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.raw_sources.hooks import TABULAR_RULES, TabularRules
from polmorfex.pipeline.row_compaction import ROW_COMPACTIONS
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS,
    SINGLETON_LISTS,
)
from polmorfex.pipeline.source_words.dropped_columns import DROPPED_COLUMNS
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.source_modules.unisegments_metamorphosis.adapter import (
    unisegments,
)
from polmorfex.source_modules.unisegments_metamorphosis.broken_items import (
    BROKEN_ITEMS,
)
from polmorfex.source_modules.unisegments_metamorphosis.cleanup import (
    UD_FEATURES,
    UniSegmentsCompaction,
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

TABULAR_RULES.register(
    "unisegments_metamorphosis", TabularRules(annotated=True)
)

LISTED_CONDITIONS.register(
    "unisegments_metamorphosis",
    (
        Condition("repeated_form", "form", "repeated"),
        Condition("repeated_lemma", "lemma", "repeated"),
        Condition("repeated_segmentation", "segmentation", "repeated"),
        Condition("missing_upos", "upos", "empty"),
        Condition("form_with_person", "person"),
        Condition("form_with_pron_type", "pron_type"),
        Condition("form_with_other_feats", "other_feats"),
    ),
)

ROW_COMPACTIONS.register("unisegments_metamorphosis", UniSegmentsCompaction())

DROPPED_COLUMNS.register(
    "unisegments_metamorphosis",
    {
        "records": {"person": "", "pron_type": "", "other_feats": ""},
    },
)

ADAPTERS.register(
    "unisegments_metamorphosis",
    partial(Row.adapt, adapter=unisegments),
)

SOURCE_READERS.register(
    "unisegments_metamorphosis",
    partial(RawSource.native_words, fields=("form",)),
)
