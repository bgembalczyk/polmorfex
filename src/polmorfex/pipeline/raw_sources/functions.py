"""Functions of the ``raw_sources`` stage."""

import gzip
import zipfile
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources.constants import (
    HEADERLESS,
    SPLIT_SOURCES,
)
from polmorfex.pipeline.raw_sources.hooks import (
    XML_GZ_EXPORTERS,
    ZIP_EXPORTERS,
)
from polmorfex.pipeline.raw_sources.json_export import export_json
from polmorfex.pipeline.raw_sources.named_tuples import ExportedJob
from polmorfex.pipeline.raw_sources.tables import Tables
from polmorfex.pipeline.raw_sources.tabular import tabular
from polmorfex.sources import raw_source_path

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.dataclasses import Input


def export_zip(tables: Tables, path: Path) -> None:
    """Export a ZIP archive with the exporter of its source."""
    exporter = ZIP_EXPORTERS.get(tables.source)
    if exporter is None:
        msg = f"Unsupported archive source: {tables.source}"
        raise ValueError(msg)
    with zipfile.ZipFile(path) as archive:
        exporter(tables, path, archive)


def export_file(tables: Tables, path: Path) -> None:
    """Export ``path`` with the exporter that matches its type."""
    if path.name.endswith((".jsonl", ".jsonl.gz", ".json")):
        export_json(tables, path)
    elif path.suffix == ".zip":
        export_zip(tables, path)
    elif (
        path.name.endswith(".xml.gz")
        and (xml_gz := XML_GZ_EXPORTERS.get(tables.source)) is not None
    ):
        xml_gz(tables, path)
    elif path.name.endswith(".tab.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            tabular(tables, handle, HEADERLESS[tables.source])
    elif path.suffix in {".tsv", ".useg", ".tab"}:
        with path.open(encoding="utf-8") as handle:
            tabular(tables, handle, HEADERLESS.get(tables.source))
    else:
        msg = f"Unsupported raw source file: {path}"
        raise ValueError(msg)


def export(
    root: Path,
    public: frozenset[str],
    flat: frozenset[str],
    items: tuple[Input, ...],
) -> ExportedJob:
    """Export the inputs of one job and return its summary.

    A job is one input, or all the inputs of a split source, which share
    their tables. The tables of a source with a single job go straight
    into the directory of the source; with several, each input gets its
    own. The summary names the tables by the declared path of the input,
    or by the source for a split source, and lists every input.
    """
    first = items[0]
    split_source = first.source in SPLIT_SOURCES
    source_dir = root / first.source
    directory = (
        source_dir
        if first.source in flat
        else source_dir / first.declared_path
    )
    if not directory.resolve().is_relative_to(source_dir.resolve()):
        msg = (
            f"Raw export path escapes source directory: {first.declared_path}"
        )
        raise ValueError(msg)
    inputs: dict[str, dict[str, object]] = {}
    with ExitStack() as stack:
        tables = Tables(
            stack, directory, first.source, public=first.source in public
        )
        for item in items:
            tables.split = item.split
            path = raw_source_path(item.path)
            export_file(tables, path)
            inputs[item.declared_path] = {
                "bytes": path.stat().st_size,
            }
    return ExportedJob(
        first.source,
        first.source if split_source else first.declared_path,
        {name: table.summary(root) for name, table in tables.tables.items()},
        sum(table.rows for table in tables.tables.values()),
        inputs,
    )
