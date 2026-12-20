"""Stage 00b: the Stage 00a tables, copied as tab-separated tables.

Every record of every table of a source becomes one row, with the cells
in the form that ``read_raw_records`` gives them: structured values as
compact JSON text, other values as escaped text, and a missing key as
an empty cell. Some sources are reshaped: ``lifted_tables`` drops
columns and gives the keys of JSON values columns of their own,
``ccpl_table`` spreads the tags of a CCPL sentence over columns, and
``token_rows`` replaces the row of a CCPL or NKJP1M sentence by a row
for each token. The words of the records are found in Stage 00c.
"""

import shutil
import time
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from polmorfex.core.constants import SAMPLE_MODULUS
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
from polmorfex.pipeline import ccpl_table, lifted_tables
from polmorfex.pipeline.sample_words import (
    in_sample,
    row_words,
    sample_key,
)
from polmorfex.pipeline.singleton_lists import (
    DEFER_METADATA_COLUMNS,
    DEFERRED_DIRNAME,
    MULTI_ELEMENT_REASON,
    UNWRAPPED_LISTS_KEY,
    UNWRAPPED_OBJECTS_KEY,
    expand_columns,
    singleton_columns_for,
    spread_unwrapped_objects,
    unwrap_row,
    unwrapped_objects_for,
)
from polmorfex.pipeline.token_rows import TokenRows
from polmorfex.pipeline.word_extraction import (
    RawSource,
    read_raw_records,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

TSV_SUFFIX = ".tsv"


@dataclass(frozen=True, slots=True)
class Reshape:
    """How a source's table differs from its Stage 00a table.

    The functions take the Stage 00a summary of the table.
    """

    columns: Callable[[dict[str, Any]], list[str]]
    json_columns: Callable[[dict[str, Any]], list[str]]
    splitter: Callable[[str], Callable[[dict[str, str]], dict[str, str]]]
    described: Callable[[dict[str, Any]], dict[str, Any]]
    tokens: TokenRows | None = None
    partition: str | None = None


def lifted(
    source: str,
    tokens: TokenRows | None = None,
    partition: str | None = None,
) -> Reshape:
    """Return the reshape of a source in ``LIFTS``."""

    def lift(table: dict[str, Any]) -> lifted_tables.Lift:
        return lifted_tables.lift_of(source, table["path"])

    return Reshape(
        lambda table: lift(table).columns_of(table["columns"]),
        lambda table: lift(table).json_columns_of(
            table["columns"], table["json_columns"]
        ),
        lambda path: lifted_tables.splitter(source, path),
        lambda table: lift(table).describe(table["columns"]),
        tokens,
        partition,
    )


TOKEN_ROWS = {
    "nkjp1m": TokenRows(
        ("cposes", "lemmas", "nps", "poses", "tags", "tokens"),
        shared=("dataset",),
    ),
}
# A table of these sources has a table for each value of the column.
PARTITIONS = {"korba": "layer"}
RESHAPED = {
    "ccpl": Reshape(
        lambda _: list(ccpl_table.COLUMNS),
        lambda _: list(ccpl_table.JSON_COLUMNS),
        lambda _: ccpl_table.split_record,
        lambda _: {},
        ccpl_table.TOKEN_ROWS,
    ),
    **{
        source: lifted(source, TOKEN_ROWS.get(source), PARTITIONS.get(source))
        for source in lifted_tables.LIFTS
    },
}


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
    deferred: int = 0


def mergeable(raw: RawSource) -> bool:
    """Tell whether all files of a source have the same tables.

    Files with the same tables, columns and JSON columns are written to
    one table, one file after the other.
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


def table_rows(
    raw: RawSource,
    table: str,
    files: list[str],
    reshaped: Reshape | None,
) -> Iterator[tuple[str, dict[str, str]]]:
    """Yield the rows of the ``table`` of ``files`` with a sample key.

    The rows of one record have the same key. If the rows are tokens,
    their ``sentence`` counts the records over all the ``files``.
    """
    source = raw.source
    path = raw.files[files[0]][table]["path"]
    split = reshaped.splitter(path) if reshaped else None
    tokens = reshaped.tokens if reshaped else None
    columns = reshaped.columns(raw.files[files[0]][table]) if reshaped else []
    number = 0
    for file in files:
        raw_table = raw.files[file][table]
        for record in read_raw_records(
            raw.root / raw_table["path"], file, table, raw_table
        ):
            number += 1
            if split:
                cells = split(record.cells)
            elif len(record.cells) == len(raw_table["columns"]):
                cells = record.cells
            else:
                msg = (
                    f"Stage 00a row {record.number} of {source}/{table}"
                    " has keys outside its columns"
                )
                raise ValueError(msg)
            key = f"{file}\t{record.number}"
            if tokens:
                cells = {name: cells[name] for name in columns}
            rows = tokens.explode(cells, number) if tokens else [cells]
            for row in rows:
                yield key, row


def partition_name(value: str) -> str:
    """Return the name of the table of the rows with a ``value``."""
    name = value.removesuffix(".xml")
    if not name or "/" in name or name.startswith("."):
        msg = f"Cannot name a Stage 00b table after {value!r}"
        raise ValueError(msg)
    return name


def open_writer(
    stack: ExitStack, target: Path, columns: list[str]
) -> SampledTsvWriter:
    """Open a ``SampledTsvWriter`` for ``target`` and its sample."""
    return SampledTsvWriter(
        stack,
        (target, target.with_name(f"sample_{target.name}")),
        columns,
        public_sources=0,
    )


def deferred_summary(
    root: Path,
    writer: SampledTsvWriter,
    columns: list[str],
    json_columns: list[str],
    by_columns: dict[str, int],
) -> dict[str, Any]:
    """Return the summary dictionary of one deferred table."""
    entry = writer.summary(root)
    entry["columns"] = [*columns, *DEFER_METADATA_COLUMNS]
    entry["json_columns"] = list(json_columns)
    entry["reasons"] = {MULTI_ELEMENT_REASON: sum(by_columns.values())}
    entry["by_columns"] = dict(sorted(by_columns.items()))
    return entry


@dataclass(slots=True)
class TableWriters:
    """Active and deferred TSV writers for one Stage 00b table."""

    root: Path
    source: str
    columns: list[str]
    active_columns: list[str]
    json_columns: list[str]
    unwrapped: tuple[str, ...]
    unwrapped_objs: dict[str, tuple[str, ...]]
    public: bool
    active: dict[str, SampledTsvWriter]
    deferred: dict[str, SampledTsvWriter]
    deferred_by_cols: dict[str, dict[str, int]]

    def write(
        self,
        stack: ExitStack,
        part: str,
        target: Path,
        row: dict[str, str],
        key: str,
    ) -> None:
        """Write one row to the active or deferred table."""
        if part not in self.active:
            self.active[part] = open_writer(stack, target, self.active_columns)
        words = row_words(self.source, row, self.json_columns)
        word = sample_key(words, row.get("id") or key)
        sampled = (
            in_sample(words)
            if words
            else in_canary_sample(word, SAMPLE_MODULUS)
        )
        processed, multi_cols = unwrap_row(row, self.unwrapped)
        if multi_cols:
            if part not in self.deferred:
                deferred_target = (
                    self.root
                    / DEFERRED_DIRNAME
                    / target.relative_to(self.root)
                )
                self.deferred[part] = open_writer(
                    stack,
                    deferred_target,
                    [*self.columns, *DEFER_METADATA_COLUMNS],
                )
            cols_text = ",".join(multi_cols)
            values = (
                *(processed[column] for column in self.columns),
                MULTI_ELEMENT_REASON,
                cols_text,
            )
            self.deferred[part].write_public(
                values,
                [*values, self.source] if self.public else None,
                sampled=sampled,
                key=word,
            )
            counts = self.deferred_by_cols.setdefault(part, {})
            counts[cols_text] = counts.get(cols_text, 0) + 1
            return
        if self.unwrapped_objs:
            processed = spread_unwrapped_objects(
                processed, self.unwrapped_objs
            )
        values = tuple(processed[column] for column in self.active_columns)
        self.active[part].write_public(
            values,
            [*values, self.source] if self.public else None,
            sampled=sampled,
            key=word,
        )


def export_table(
    root: Path,
    raw: RawSource,
    table: str,
    files: list[str],
    *,
    public: bool,
) -> dict[str, dict[str, Any]]:
    """Copy the ``table`` of ``files`` to TSVs and summarize them.

    The result has the table, or a table for each value of its
    partition column, in the order of their first rows.
    """
    source = raw.source
    first = raw.files[files[0]][table]
    reshaped = RESHAPED.get(source)
    columns = reshaped.columns(first) if reshaped else list(first["columns"])
    tokens = reshaped.tokens if reshaped else None
    partition = reshaped.partition if reshaped else None
    if tokens:
        columns = tokens.columns_of(columns)
    json_list = (
        reshaped.json_columns(first)
        if reshaped
        else list(first["json_columns"])
    )
    unwrapped = singleton_columns_for(source, columns)
    unwrapped_objs = unwrapped_objects_for(source, unwrapped)
    active_columns = expand_columns(columns, unwrapped_objs)
    active_json = expand_columns(json_list, unwrapped_objs)
    merged = len(files) > 1
    name = Path(first["path"]).with_suffix(TSV_SUFFIX)
    path = root / (Path(source) / name.name if merged else name)
    writers = TableWriters(
        root=root,
        source=source,
        columns=columns,
        active_columns=active_columns,
        json_columns=json_list,
        unwrapped=unwrapped,
        unwrapped_objs=unwrapped_objs,
        public=public,
        active={},
        deferred={},
        deferred_by_cols={},
    )
    with ExitStack() as stack:
        for key, row in table_rows(raw, table, files, reshaped):
            part = partition_name(row[partition]) if partition else table
            target = (
                path.with_name(f"{part}{TSV_SUFFIX}") if partition else path
            )
            writers.write(stack, part, target, row, key)
    summaries = {}
    for part, writer in writers.active.items():
        summary = writer.summary(root)
        summary["columns"] = active_columns
        summary["json_columns"] = active_json
        if unwrapped:
            summary[UNWRAPPED_LISTS_KEY] = list(unwrapped)
        if unwrapped_objs:
            summary[UNWRAPPED_OBJECTS_KEY] = {
                name: list(keys) for name, keys in unwrapped_objs.items()
            }
        if tokens:
            summary.update(tokens.describe())
        elif reshaped:
            summary.update(reshaped.described(first))
        if part in writers.deferred:
            summary["deferred_file"] = deferred_summary(
                root,
                writers.deferred[part],
                columns,
                json_list,
                writers.deferred_by_cols[part],
            )
        summaries[part] = summary
    return summaries


def export_source(
    root: Path, public: frozenset[str], raw: RawSource
) -> tuple[str, dict[str, dict[str, dict[str, Any]]], int, int]:
    """Copy every table of one source and return its summary."""
    shutil.rmtree(root / raw.source, ignore_errors=True)
    shutil.rmtree(root / DEFERRED_DIRNAME / raw.source, ignore_errors=True)
    tables: dict[str, dict[str, dict[str, Any]]] = {}
    rows = 0
    deferred = 0
    files = raw.ordered_files()
    if mergeable(raw):
        groups = {raw.source: files}
    else:
        groups = {file: [file] for file in files}
    for key, members in groups.items():
        for table in raw.files[members[0]]:
            summaries = export_table(
                root, raw, table, members, public=raw.source in public
            )
            for name, summary in summaries.items():
                tables.setdefault(key, {})[name] = summary
                rows += int(summary["rows"])
                if "deferred_file" in summary:
                    deferred += int(summary["deferred_file"]["rows"])
    return raw.source, tables, rows, deferred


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
            "stats": {
                "per_source": {},
                "total_records": 0,
                "deferred_per_source": {},
                "total_deferred": 0,
            },
        }
    )
    summary.pop("pipeline_sources", None)
    summary["stats"].setdefault("deferred_per_source", {})
    if not opts.sources:
        summary["tables"] = {}
        summary["stats"]["per_source"] = {}
        summary["stats"]["deferred_per_source"] = {}
    public = public_source_ids(opts.sources_dir)
    inputs = [
        RawSource(opts.raw_dir, source, raw_summary["tables"][source])
        for source in selected
    ]
    for source, tables, count, deferred_count in parallel_map(
        partial(export_source, opts.output_dir, public),
        inputs,
        min(len(inputs), worker_count(opts.workers)),
    ):
        summary["tables"][source] = tables
        summary["stats"]["per_source"][source] = count
        if deferred_count:
            summary["stats"]["deferred_per_source"][source] = deferred_count
        else:
            summary["stats"]["deferred_per_source"].pop(source, None)
        summary["stats"]["total_records"] = sum(
            summary["stats"]["per_source"].values()
        )
        summary["stats"]["total_deferred"] = sum(
            summary["stats"]["deferred_per_source"].values()
        )
        summary["tables"] = dict(sorted(summary["tables"].items()))
        summary["stats"]["per_source"] = dict(
            sorted(summary["stats"]["per_source"].items())
        )
        summary["stats"]["deferred_per_source"] = dict(
            sorted(summary["stats"]["deferred_per_source"].items())
        )
    write_summary_yaml(summary_path, summary, public_keys=("stats",))
    return SourceWordsResult(
        summary_path,
        len(selected),
        sum(summary["stats"]["per_source"][source] for source in selected),
        round(time.perf_counter() - t0, 2),
        deferred=sum(
            summary["stats"]["deferred_per_source"].get(source, 0)
            for source in selected
        ),
    )
