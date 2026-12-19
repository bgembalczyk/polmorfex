"""Functions of the ``raw_sources`` stage."""

import csv
import gzip
import io
import time
import zipfile
from collections import Counter
from contextlib import ExitStack
from functools import partial
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    atomic_stage,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import RAW_SOURCES_DIRNAME
from polmorfex.core.source_flags import public_source_ids, select_sources
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.raw_sources.dataclasses import (
    Input,
    RawSourcesOptions,
    RawSourcesResult,
)
from polmorfex.pipeline.raw_sources.json_export import export_json
from polmorfex.pipeline.raw_sources.parquet_export import export_parquet
from polmorfex.pipeline.raw_sources.pdf_export import export_pdf
from polmorfex.pipeline.raw_sources.tables import Tables
from polmorfex.pipeline.raw_sources.tabular import tabular
from polmorfex.pipeline.raw_sources.text_export import export_text
from polmorfex.pipeline.raw_sources.xml_export import (
    export_wordnet,
    export_xml_archive,
)
from polmorfex.readers.lexical import WFN_MEMBER
from polmorfex.sources import (
    compute_sha256,
    raw_source_path,
    resolve_file_path,
)

if TYPE_CHECKING:
    from pathlib import Path


def export_zip(tables: Tables, path: Path) -> None:
    """Export a ZIP archive according to its source."""
    with zipfile.ZipFile(path) as archive:
        if tables.source in {"ccpl", "korba"}:
            export_xml_archive(tables, archive)
        elif tables.source == "polish_wfn":
            docs = tables.jsonl("archive_text", ("member", "line", "text"))
            for member in archive.infolist():
                if member.is_dir():
                    continue
                with archive.open(member) as raw:
                    handle = io.TextIOWrapper(raw, encoding="utf-8")
                    if member.filename == WFN_MEMBER:
                        tabular(
                            tables,
                            handle,
                            (
                                "node_id",
                                "word",
                                "field_3",
                                "field_4",
                                "parent_id",
                            ),
                        )
                    else:
                        for number, line in enumerate(handle, start=1):
                            tables.row(
                                docs,
                                (
                                    member.filename,
                                    number,
                                    line.rstrip("\r\n"),
                                ),
                            )
        elif tables.source == "ban_pl":
            password = (
                path.with_name("password.txt")
                .read_text(encoding="utf-8")
                .strip()
                .encode()
            )
            with archive.open("BAN-PL.csv", pwd=password) as raw:
                rows = csv.reader(
                    io.TextIOWrapper(raw, encoding="utf-8", newline="")
                )
                columns = next(rows)
                table = tables.jsonl("records", columns)
                for row in rows:
                    if len(row) != len(columns):
                        msg = "Malformed BAN-PL CSV row"
                        raise ValueError(msg)
                    tables.row(table, row)
        else:
            msg = f"Unsupported archive source: {tables.source}"
            raise ValueError(msg)


def export_file(tables: Tables, path: Path) -> None:
    """Export ``path`` with the exporter that matches its type."""
    if path.name.endswith((".jsonl", ".jsonl.gz", ".json")):
        export_json(tables, path)
    elif path.suffix == ".parquet":
        export_parquet(tables, path)
    elif path.suffix == ".zip":
        export_zip(tables, path)
    elif path.name.endswith(".xml.gz") and tables.source == "plwordnet":
        export_wordnet(tables, path)
    elif path.name.endswith(".tab.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            tabular(tables, handle, HEADERLESS[tables.source])
    elif path.suffix in {".tsv", ".useg", ".tab"}:
        with path.open(encoding="utf-8") as handle:
            tabular(tables, handle, HEADERLESS.get(tables.source))
    elif path.suffix == ".pdf":
        export_pdf(tables, path)
    elif path.suffix == ".txt":
        export_text(tables, path)
    else:
        msg = f"Unsupported raw source file: {path}"
        raise ValueError(msg)


def export(
    root: Path, public: frozenset[str], item: Input
) -> tuple[str, str, dict[str, dict[str, object]], int, dict[str, object]]:
    """Export one input of a source and return its summary."""
    source_dir = root / item.source
    directory = source_dir / item.declared_path
    if not directory.resolve().is_relative_to(source_dir.resolve()):
        msg = f"Raw export path escapes source directory: {item.declared_path}"
        raise ValueError(msg)
    path = raw_source_path(item.path)
    with ExitStack() as stack:
        tables = Tables(
            stack,
            directory,
            item.source,
            public=item.source in public,
        )
        export_file(tables, path)
    return (
        item.source,
        item.declared_path,
        {name: table.summary(root) for name, table in tables.tables.items()},
        sum(table.rows for table in tables.tables.values()),
        {
            "sha256": compute_sha256(path),
            "bytes": path.stat().st_size,
            "declared_sha256": item.declared_sha256,
        },
    )


@atomic_stage(RawSourcesOptions)
def export_raw_sources(
    options: RawSourcesOptions | None = None,
) -> RawSourcesResult:
    """Export every declared source file in its native structure."""
    t0 = time.perf_counter()
    opts = options if options is not None else RawSourcesOptions()
    summary_path = prepare_output_dir(opts.output_dir)
    manifests = select_sources(opts.sources_dir, opts.source_ids)
    inputs = [
        Input(
            manifest.source_id,
            item.path,
            resolve_file_path(manifest, item, opts.downloads_dir),
            item.sha256,
        )
        for manifest in manifests
        for item in manifest.files
    ]
    counts: Counter[str] = Counter()
    tables: dict[str, dict[str, dict[str, dict[str, object]]]] = {}
    input_files: dict[str, dict[str, dict[str, object]]] = {}
    for source, file, exported, count, input_file in parallel_map(
        partial(export, opts.output_dir, public_source_ids(opts.sources_dir)),
        inputs,
        worker_count(opts.workers),
    ):
        counts[source] += count
        tables.setdefault(source, {})[file] = exported
        input_files.setdefault(source, {})[file] = input_file
    write_summary_yaml(
        summary_path,
        {
            "stage": RAW_SOURCES_DIRNAME,
            "description": "Source-native JSONL records before normalization.",
            "tables": tables,
            "input_files": input_files,
            "stats": {
                "per_source": dict(sorted(counts.items())),
                "total_records": counts.total(),
            },
        },
        public_keys=("stats",),
    )
    return RawSourcesResult(
        summary_path,
        len(tables),
        counts.total(),
        round(time.perf_counter() - t0, 2),
    )
