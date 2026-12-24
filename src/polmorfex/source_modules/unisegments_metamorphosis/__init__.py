"""Registrations of ``unisegments_metamorphosis``."""

from functools import partial

from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.lifted_tables.constants import UD_FEATURES
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.raw_sources.hooks import TABULAR_RULES, TabularRules
from polmorfex.pipeline.singleton_lists.constants import (
    SINGLETON_LISTS,
    SPARSE_COLUMNS,
    UNISEGMENTS_SPARSE,
)
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.lexical.parsers import RICH_PARSERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.unisegments_metamorphosis.adapter import (
    unisegments,
)
from polmorfex.source_modules.unisegments_metamorphosis.constants import (
    UNISEGMENTS_COLUMNS,
)
from polmorfex.source_modules.unisegments_metamorphosis.parsers import (
    parse_metamorphosis,
    parse_metamorphosis_rich,
)
from polmorfex.source_modules.unisegments_metamorphosis.reader import (
    UnisegmentsMetamorphosisReader,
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
    partial(adapt, adapter=unisegments),
)

HEADERLESS.register(
    "unisegments_metamorphosis",
    UNISEGMENTS_COLUMNS,
)

SINGLETON_LISTS.register(
    "unisegments_metamorphosis",
    tuple(
        f"annotation_json.UD_feats.{feat}"
        for feat in UD_FEATURES
        if f"annotation_json.UD_feats.{feat}" not in UNISEGMENTS_SPARSE
    ),
)

SPARSE_COLUMNS.register(
    "unisegments_metamorphosis",
    UNISEGMENTS_SPARSE,
)

SOURCE_READERS.register(
    "unisegments_metamorphosis",
    partial(native_words, fields=("form",)),
)

READERS_BY_ID.register(
    "unisegments_metamorphosis",
    UnisegmentsMetamorphosisReader,
)

TABULAR_RULES.register(
    "unisegments_metamorphosis", TabularRules(annotated=True)
)

RICH_PARSERS[parse_metamorphosis] = parse_metamorphosis_rich
