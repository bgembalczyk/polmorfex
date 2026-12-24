"""Registrations of ``plwordnet``."""

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.lifted_tables.constants import (
    PLWN_DC,
    PLWN_RELATION_ATTRIBUTES,
    PLWN_SENSE_ATTRIBUTES,
)
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.hooks import XML_GZ_EXPORTERS
from polmorfex.pipeline.raw_sources.xml_export import export_wordnet
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS,
    SPARSE_COLUMNS,
)
from polmorfex.pipeline.singleton_lists.dataclasses import DerivedTemplateSpec
from polmorfex.pipeline.singleton_lists.registry import (
    DERIVED_TEMPLATE_COLUMNS,
)
from polmorfex.pipeline.text_cleanup import TEXT_CLEANUP_SPECS, TextCleanupSpec
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.plwordnet.extractor import wordnet
from polmorfex.source_modules.plwordnet.normalizer import plwn
from polmorfex.source_modules.plwordnet.reader import PlWordNetReader

# The non-standard license of plWordNet; only this source accepts it.
PLWORDNET_LICENSE = "LicenseRef-plWordNet"

SPECS_BY_ID.register(
    "plwordnet",
    SourceSpec.of(
        "plwordnet",
        Capability.DICTIONARY,
        Capability.RELATIONS,
        extra_licenses=frozenset({PLWORDNET_LICENSE}),
    ),
)

SAMPLE_FIELDS.register(
    "plwordnet",
    ("written_form",),
)

LIFTS.register(
    "plwordnet",
    Lift(
        tables={
            # The lemma is in ``written_form`` and
            # ``part_of_speech``; the senses and their relations
            # are in the children.
            "lexical_entries": Lift(
                drop=frozenset({"lexicon"}),
                lists={
                    "record.children": ("tag", "attributes", "children"),
                    "record.children.attributes": PLWN_SENSE_ATTRIBUTES,
                    "record.children.children": (
                        "tag",
                        "attributes",
                        "text",
                    ),
                    "record.children.children.attributes": (
                        PLWN_RELATION_ATTRIBUTES
                    ),
                },
                objects={"record": ("children",)},
                skip={
                    "record": ("tag", "attributes", "text", "tail"),
                    "record.children": ("text", "tail"),
                    "record.children.attributes": (
                        "writtenForm",
                        "partOfSpeech",
                    ),
                    "record.children.children": ("tail",),
                },
                depths={
                    "record.children.children": 2,
                    "record.children.children.attributes": 2,
                },
                nullable=frozenset(
                    {
                        "record.children.attributes",
                        "record.children.children.attributes",
                    }
                ),
            ),
            # The definitions, examples and relations of a synset.
            "synsets": Lift(
                drop=frozenset({"lexicon"}),
                lists={
                    "record.children": ("tag", "attributes", "text"),
                    "record.children.attributes": PLWN_RELATION_ATTRIBUTES,
                },
                objects={
                    "record": ("attributes", "children"),
                    "record.attributes": ("ili", "partOfSpeech"),
                },
                skip={
                    "record": ("tag", "text", "tail"),
                    "record.attributes": ("id",),
                    "record.children": ("tail",),
                },
                nullable=frozenset({"record.children.attributes"}),
            ),
        }
    ),
)

ADAPTERS.register(
    "plwordnet",
    plwn,
)

SPARSE_COLUMNS.register(
    "plwordnet",
    (
        "record.children.children.attributes.note",
        f"record.children.children.attributes.{PLWN_DC}identifier",
        f"record.children.children.attributes.{PLWN_DC}relation",
        "record.children.attributes.note",
        f"record.children.attributes.{PLWN_DC}identifier",
        f"record.children.attributes.{PLWN_DC}relation",
    ),
)

CONSTANT_COLUMNS.register(
    "plwordnet",
    {"dataset": "plwordnet"},
)

DERIVED_TEMPLATE_COLUMNS.register(
    "plwordnet",
    {"id": DerivedTemplateSpec("position", "plwn-ent-")},
)

TEXT_CLEANUP_SPECS.register(
    "plwordnet",
    TextCleanupSpec(
        normalize_newlines=True,
        strip_plain_columns=("written_form",),
        strip_nested_json_columns=(
            "record.children.text",
            "record.children.children.text",
        ),
    ),
)

SOURCE_READERS.register(
    "plwordnet",
    wordnet,
)

READERS_BY_ID.register(
    "plwordnet",
    PlWordNetReader,
)

XML_GZ_EXPORTERS.register("plwordnet", export_wordnet)
