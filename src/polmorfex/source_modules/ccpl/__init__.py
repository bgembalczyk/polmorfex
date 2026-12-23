"""Registrations of ``ccpl``."""

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_TOKEN_COLUMNS
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.hooks import (
    XML_ARCHIVE_RULES,
    ZIP_EXPORTERS,
    XmlArchiveRules,
)
from polmorfex.pipeline.raw_sources.xml_export import export_xml_zip
from polmorfex.pipeline.sample_words import RECORD_WORDS
from polmorfex.pipeline.singleton_lists.constants import (
    SINGLETON_LISTS,
    SPARSE_COLUMNS,
)
from polmorfex.pipeline.source_words.registry import RESHAPED
from polmorfex.pipeline.source_words.reshape import Reshape
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.ccpl import table as ccpl_table
from polmorfex.source_modules.ccpl.adapter import ccpl
from polmorfex.source_modules.ccpl.extractor import ccpl as ccpl_
from polmorfex.source_modules.ccpl.reader import CcplReader
from polmorfex.source_modules.ccpl.sample_words import ccpl_words
from polmorfex.source_modules.ccpl.table.constants import SEGMENT_COLUMNS

SPECS_BY_ID.register(
    "ccpl",
    SourceSpec.of("ccpl", Capability.RELATIONS),
)

SAMPLE_TOKEN_COLUMNS.register(
    "ccpl",
    "orth",
)

ADAPTERS.register(
    "ccpl",
    ccpl,
)

SINGLETON_LISTS.register(
    "ccpl",
    ("lex.base", "lex.ctag"),
)

SPARSE_COLUMNS.register(
    "ccpl",
    SEGMENT_COLUMNS,
)

SOURCE_READERS.register(
    "ccpl",
    ccpl_,
)

RESHAPED.register(
    "ccpl",
    Reshape(
        lambda _: list(ccpl_table.COLUMNS),
        lambda _: list(ccpl_table.JSON_COLUMNS),
        lambda _: ccpl_table.split_record,
        lambda _: {},
        ccpl_table.TOKEN_ROWS,
    ),
)

READERS_BY_ID.register(
    "ccpl",
    CcplReader,
)

ZIP_EXPORTERS.register("ccpl", export_xml_zip)
XML_ARCHIVE_RULES.register("ccpl", XmlArchiveRules(root_row_when_empty=True))

RECORD_WORDS.register("ccpl", ccpl_words)
