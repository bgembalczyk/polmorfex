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
from polmorfex.pipeline.raw_sources.constants import (
    HEADERLESS,
    SPLIT_SOURCES,
)
from polmorfex.pipeline.raw_sources.dataclasses import (
    Input,
    RawSourcesOptions,
    RawSourcesResult,
)
from polmorfex.pipeline.raw_sources.json_export import export_json
from polmorfex.pipeline.raw_sources.named_tuples import ExportedJob
from polmorfex.pipeline.raw_sources.parquet_export import export_parquet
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
    is_reference_file,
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
            # The README and sub-licences in the archive are not data.
            with archive.open(WFN_MEMBER) as raw:
                tabular(
                    tables,
                    io.TextIOWrapper(raw, encoding="utf-8"),
                    (
                        "node_id",
                        "word",
                        "field_3",
                        "field_4",
                        "parent_id",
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
    elif path.suffix == ".txt":
        export_text(tables, path)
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
                "sha256": compute_sha256(path),
                "bytes": path.stat().st_size,
                "declared_sha256": item.declared_sha256,
            }
    return ExportedJob(
        first.source,
        first.source if split_source else first.declared_path,
        {name: table.summary(root) for name, table in tables.tables.items()},
        sum(table.rows for table in tables.tables.values()),
        inputs,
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
            item.split,
        )
        for manifest in manifests
        for item in manifest.files
        if not is_reference_file(item.path)
    ]
    jobs: list[tuple[Input, ...]] = []
    for item in inputs:
        if (
            item.source in SPLIT_SOURCES
            and jobs
            and (jobs[-1][0].source == item.source)
        ):
            jobs[-1] = (*jobs[-1], item)
        else:
            jobs.append((item,))
    flat = frozenset(
        source
        for source, number in Counter(job[0].source for job in jobs).items()
        if number == 1
    )
    counts: Counter[str] = Counter()
    tables: dict[str, dict[str, dict[str, dict[str, object]]]] = {}
    input_files: dict[str, dict[str, dict[str, object]]] = {}
    for exported in parallel_map(
        partial(
            export,
            opts.output_dir,
            public_source_ids(opts.sources_dir),
            flat,
        ),
        jobs,
        worker_count(opts.workers),
    ):
        counts[exported.source] += exported.rows
        source_tables = tables.setdefault(exported.source, {})
        source_tables[exported.label] = exported.tables
        input_files.setdefault(exported.source, {}).update(exported.inputs)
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
