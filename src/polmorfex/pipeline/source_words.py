"""Stage 00b: the Stage 00a tables, copied as tab-separated tables.

Nothing is dropped or interpreted. Every record of every table of a
source becomes one row, with the cells in the form that
``read_raw_records`` gives them: structured values as compact JSON text,
other values as escaped text, and a missing key as an empty cell. The
words of the records are found in Stage 00c.
"""

import shutil
import time
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

import yaml

from polmorfex.core.io import (
    SampledTsvWriter,
    atomic_stage,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_SOURCES_DIR,
    SOURCE_WORDS_DIRNAME,
    SUMMARY_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids, require_supported
from polmorfex.pipeline.word_extraction import (
    FILE_COLUMN,
    ROW_COLUMN,
    SAMPLE_MODULUS,
    RawSource,
    read_raw_records,
)

TSV_SUFFIX = ".tsv"


@dataclass(frozen=True, slots=True)
class SourceWordsOptions:
    """Paths and optional source IDs for Stage 00b."""

    raw_dir: Path = DEFAULT_RAW_SOURCES_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    output_dir: Path = DEFAULT_SOURCE_WORDS_DIR
    sources: tuple[str, ...] = ()
    workers: int | None = None


@dataclass(frozen=True, slots=True)
class SourceWordsResult:
    """Summary of the exported tables."""

    summary_path: Path
    sources: int
    records: int
    elapsed_seconds: float


def mergeable(raw: RawSource) -> bool:
    """Tell whether all files of a source have the same tables.

    Files with the same tables, columns and JSON columns are written to
    one table, with the file of each record in a ``source_file`` column.
    """
    files = list(raw.files.values())
    first = files[0]
    return len(files) > 1 and all(
        tables.keys() == first.keys()
        and all(
            tables[name]["columns"] == first[name]["columns"]
            and tables[name]["json_columns"] == first[name]["json_columns"]
            for name in tables
        )
        for tables in files[1:]
    )


def export_table(
    root: Path,
    raw: RawSource,
    table: str,
    files: list[str],
    *,
    public: bool,
) -> dict[str, Any]:
    """Copy the ``table`` of ``files`` to one TSV and summarize it."""
    source = raw.source
    first = raw.files[files[0]][table]
    columns = list(first["columns"])
    merged = len(files) > 1
    leading = (FILE_COLUMN, ROW_COLUMN) if merged else (ROW_COLUMN,)
    header = (*leading, *columns)
    if len(set(header)) != len(header):
        msg = f"Duplicate Stage 00b column in {source}/{table}: {header}"
        raise ValueError(msg)
    name = Path(first["path"]).with_suffix(TSV_SUFFIX)
    path = root / (Path(source) / name.name if merged else name)
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (path, path.with_name(f"sample_{path.name}")),
            header,
            public_sources=0,
        )
        writer.key_columns = len(leading)
        for file in files:
            raw_table = raw.files[file][table]
            records = read_raw_records(
                raw.root / raw_table["path"], file, table, raw_table
            )
            for record in records:
                if len(record.cells) != len(columns):
                    msg = (
                        f"Stage 00a row {record.number} of {source}/{table}"
                        " has keys outside its columns"
                    )
                    raise ValueError(msg)
                values = (
                    *((file,) if merged else ()),
                    str(record.number),
                    *(record.cells[column] for column in columns),
                )
                writer.write_public(
                    values,
                    [*values, source] if public else None,
                    sampled=in_canary_sample(
                        "\t".join(values[: len(leading)]), SAMPLE_MODULUS
                    ),
                )
    summary = writer.summary(root)
    summary["columns"] = columns
    summary["tsv_columns"] = list(header)
    summary["json_columns"] = list(first["json_columns"])
    return summary


def export_source(
    root: Path, public: frozenset[str], raw: RawSource
) -> tuple[str, dict[str, dict[str, dict[str, Any]]], int]:
    """Copy every table of one source and return its summary."""
    shutil.rmtree(root / raw.source, ignore_errors=True)
    tables: dict[str, dict[str, dict[str, Any]]] = {}
    rows = 0
    files = raw.ordered_files()
    if mergeable(raw):
        groups = {raw.source: files}
    else:
        groups = {file: [file] for file in files}
    for key, members in groups.items():
        for table in raw.files[members[0]]:
            summary = export_table(
                root, raw, table, members, public=raw.source in public
            )
            tables.setdefault(key, {})[table] = summary
            rows += int(summary["rows"])
    return raw.source, tables, rows


@atomic_stage(SourceWordsOptions, preserve=lambda opts: bool(opts.sources))
def export_source_words(
    options: SourceWordsOptions | None = None,
) -> SourceWordsResult:
    """Copy the completed Stage 00a tables as tab-separated tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else SourceWordsOptions()
    raw_summary = yaml.safe_load(
        (opts.raw_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
    )
    selected = tuple(dict.fromkeys(opts.sources)) or tuple(
        sorted(raw_summary["tables"])
    )
    require_supported(selected)
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = opts.output_dir / SUMMARY_FILENAME
    summary: dict[str, Any] = (
        yaml.safe_load(summary_path.read_text(encoding="utf-8"))
        if summary_path.is_file()
        else {
            "stage": SOURCE_WORDS_DIRNAME,
            "description": "Stage 00a tables as tab-separated tables.",
            "tables": {},
            "stats": {"per_source": {}, "total_records": 0},
        }
    )
    summary.pop("pipeline_sources", None)
    if not opts.sources:
        summary["tables"] = {}
        summary["stats"]["per_source"] = {}
    public = public_source_ids(opts.sources_dir)
    inputs = [
        RawSource(opts.raw_dir, source, raw_summary["tables"][source])
        for source in selected
    ]
    for source, tables, count in parallel_map(
        partial(export_source, opts.output_dir, public),
        inputs,
        min(len(inputs), worker_count(opts.workers)),
    ):
        summary["tables"][source] = tables
        summary["stats"]["per_source"][source] = count
        summary["stats"]["total_records"] = sum(
            summary["stats"]["per_source"].values()
        )
        summary["tables"] = dict(sorted(summary["tables"].items()))
        summary["stats"]["per_source"] = dict(
            sorted(summary["stats"]["per_source"].items())
        )
    write_summary_yaml(summary_path, summary, public_keys=("stats",))
    return SourceWordsResult(
        summary_path,
        len(selected),
        sum(summary["stats"]["per_source"][source] for source in selected),
        round(time.perf_counter() - t0, 2),
    )
