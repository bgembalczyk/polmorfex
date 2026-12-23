"""Per-source hooks of the ``raw_sources`` stage.

A source package registers here what makes the export of its files
differ from the generic one; sources without an entry use the generic
exporters.
"""

import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from polmorfex.core.source_registry import SourceRegistry, SourceSet
from polmorfex.pipeline.raw_sources.tables import Tables

type ZipExporter = Callable[[Tables, Path, zipfile.ZipFile], None]
type FileExporter = Callable[[Tables, Path], None]


@dataclass(frozen=True, slots=True)
class XmlArchiveRules:
    """How the XML documents of an archive become ``records``."""

    # The layer is the member name (KORBA) instead of ``ccl``.
    layer_from_name: bool = False
    # A document without sentences still gives one row of its root.
    root_row_when_empty: bool = False


@dataclass(frozen=True, slots=True)
class TabularRules:
    """How the tab-separated files of a source are read."""

    # The last column holds JSON that is kept as a value.
    annotated: bool = False
    # Morfeusz dictionaries: skip headers, pad short rows.
    morfeusz: bool = False


ZIP_EXPORTERS: SourceRegistry[ZipExporter] = SourceRegistry("ZIP_EXPORTERS")
XML_GZ_EXPORTERS: SourceRegistry[FileExporter] = SourceRegistry(
    "XML_GZ_EXPORTERS"
)
TEXT_EXPORTERS: SourceRegistry[FileExporter] = SourceRegistry("TEXT_EXPORTERS")
XML_ARCHIVE_RULES: SourceRegistry[XmlArchiveRules] = SourceRegistry(
    "XML_ARCHIVE_RULES"
)
TABULAR_RULES: SourceRegistry[TabularRules] = SourceRegistry("TABULAR_RULES")
# Sources whose JSON pages are exported as their paragraphs alone.
PARAGRAPH_ONLY: SourceSet = SourceSet("PARAGRAPH_ONLY")
