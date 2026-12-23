"""Registrations of ``korba``."""

from functools import partial

from polmorfex.core.source_flags.constants import DISABLED_BY_DEFAULT
from polmorfex.pipeline.constants import PARTITIONS
from polmorfex.pipeline.lifted_tables.constants import (
    KORBA_ATTRIBUTES,
    KORBA_CHILDREN,
)
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.hooks import (
    XML_ARCHIVE_RULES,
    ZIP_EXPORTERS,
    XmlArchiveRules,
)
from polmorfex.pipeline.raw_sources.xml_export import export_xml_zip
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.lexical.parsers import (
    ARCHIVE_MEMBER_PARSERS,
    RICH_PARSERS,
)
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.korba.adapter import korba
from polmorfex.source_modules.korba.extractor import korba as korba_
from polmorfex.source_modules.korba.parsers import (
    parse_korba,
    parse_korba_rich,
    parse_korba_xml,
)
from polmorfex.source_modules.korba.reader import KorbaReader

DISABLED_BY_DEFAULT.register("korba")

PARTITIONS.register(
    "korba",
    "layer",
)

LIFTS.register(
    "korba",
    Lift(
        frozenset({"node_path", "tag"}),
        lists={"record.children": KORBA_CHILDREN},
        objects={
            "record": ("attributes", "children"),
            "record.attributes": KORBA_ATTRIBUTES,
        },
        skip={"record": ("tag", "text", "tail")},
    ),
)

ADAPTERS.register(
    "korba",
    partial(adapt, adapter=korba, once=False),
)

SOURCE_READERS.register(
    "korba",
    korba_,
)

READERS_BY_ID.register(
    "korba",
    KorbaReader,
)

ZIP_EXPORTERS.register("korba", export_xml_zip)
XML_ARCHIVE_RULES.register("korba", XmlArchiveRules(layer_from_name=True))

RICH_PARSERS[parse_korba] = parse_korba_rich
ARCHIVE_MEMBER_PARSERS[parse_korba] = parse_korba_xml
