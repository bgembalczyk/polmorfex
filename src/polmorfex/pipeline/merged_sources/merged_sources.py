"""Class of the ``merged_sources`` stage."""

import time
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast, override

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import (
    atomic_stage,
    load_yaml,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.io.functions import thinning_hash
from polmorfex.core.io.sampled_tsv_writer import SampledTsvWriter
from polmorfex.core.paths import MERGED_SOURCES_DIRNAME, SUMMARY_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.merged_sources.constants import (
    DATASET_COLUMN,
    SKIP_SUMMARY_KEYS,
    TABLE_KEY_COLUMNS,
    TABLE_SCHEMAS,
    TABLE_TYPES,
)
from polmorfex.pipeline.merged_sources.dataclasses import MergedSourcesOptions
from polmorfex.pipeline.parsed_sources.constants import (
    DIVIDER_COLUMN,
    DIVIDER_VALUE,
)
from polmorfex.pipeline.stage_result import StageResult
from polmorfex.sources import SourceManifest

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


def _extract_key(cells: Sequence[str], key_indices: tuple[int, int]) -> str:
    """Return primary key cell if non-empty, else fallback key cell."""
    primary, fallback = key_indices
    if 0 <= primary < len(cells) and cells[primary]:
        return cells[primary]
    if 0 <= fallback < len(cells):
        return cells[fallback]
    return ""


class _MergedTsvWriter(SampledTsvWriter):
    """Sampled TSV writer that thins rows by lexical key columns."""

    def __init__(
        self,
        stack: ExitStack,
        paths: tuple[Path, Path],
        columns: Sequence[str],
        key_indices: tuple[int, int],
    ) -> None:
        self._key_indices = key_indices
        super().__init__(stack, paths, columns)

    @override
    def _line_hash(self, line: str) -> int:
        cells = line.rstrip("\n").split("\t")
        return thinning_hash(_extract_key(cells, self._key_indices))

    @classmethod
    def open_merged(
        cls,
        stack: ExitStack,
        target: Path,
        columns: list[str],
        key_indices: tuple[int, int],
    ) -> _MergedTsvWriter:
        """Open writer for ``target`` and its ``sample_*.tsv``."""
        return cls(
            stack,
            (target, target.with_name(f"sample_{target.name}")),
            columns,
            key_indices,
        )


@dataclass(frozen=True, slots=True)
class _InputHeader:
    source: str
    path: Path
    columns: list[str]
    norm_cols: list[str]
    raw_cols: list[str]


@dataclass(frozen=True, slots=True)
class _TablePlan:
    table_type: str
    out_columns: list[str]
    divider_idx: int
    key_indices: tuple[int, int]
    inputs: list[_InputHeader]


def _collect_source_tables(
    source: str,
    node: dict[str, Any],
    root: Path,
    out: dict[str, list[tuple[str, Path]]],
) -> None:
    """Collect active Stage 00c TSV paths under ``node`` by type."""
    for key, value in node.items():
        if key in SKIP_SUMMARY_KEYS or not isinstance(value, dict):
            continue
        raw_path = value.get("path")
        if isinstance(raw_path, str):
            if key not in TABLE_SCHEMAS:
                msg = (
                    f"Unknown Stage 00c table type {key!r} "
                    f"for source {source!r}: {raw_path}"
                )
                raise ValueError(msg)
            out[key].append((source, root / raw_path))
        else:
            _collect_source_tables(source, value, root, out)


def _read_header(
    table_type: str,
    source: str,
    path: Path,
    canonical_set: frozenset[str],
) -> _InputHeader:
    """Read and validate one Stage 00c TSV header."""
    with path.open(encoding="utf-8") as reader:
        first_line = reader.readline()
    if not first_line:
        msg = f"Empty Stage 00c TSV file for {source}: {path}"
        raise ValueError(msg)
    header = split_tsv_line(first_line)
    if DIVIDER_COLUMN in header:
        div_idx = header.index(DIVIDER_COLUMN)
        norm_cols = header[:div_idx]
        raw_cols = header[div_idx + 1 :]
    else:
        norm_cols = header
        raw_cols = []
    for col in norm_cols:
        if col not in canonical_set:
            msg = (
                f"Unknown normalized column {col!r} in {source} ({path}) "
                f"for table type {table_type!r}"
            )
            raise ValueError(msg)
    return _InputHeader(
        source=source,
        path=path,
        columns=header,
        norm_cols=norm_cols,
        raw_cols=raw_cols,
    )


def _plan_table(
    table_type: str,
    raw_inputs: list[tuple[str, Path]],
) -> _TablePlan:
    """Build output column plan for one merged table type."""
    canonical = TABLE_SCHEMAS[table_type]
    canonical_set = frozenset(canonical)
    parsed_inputs: list[_InputHeader] = []
    seen_norm: set[str] = set()
    seen_raw: set[str] = set()
    raw_order: list[str] = []
    for source, path in raw_inputs:
        info = _read_header(table_type, source, path, canonical_set)
        parsed_inputs.append(info)
        seen_norm.update(info.norm_cols)
        for col in info.raw_cols:
            if col not in seen_raw:
                seen_raw.add(col)
                raw_order.append(col)
    out_norm = [col for col in canonical if col in seen_norm]
    raw_tail = [DIVIDER_COLUMN, *raw_order] if raw_order else []
    out_columns = [DATASET_COLUMN, *out_norm, *raw_tail]
    divider_idx = out_columns.index(DIVIDER_COLUMN) if raw_order else -1
    col_index = {name: idx for idx, name in enumerate(out_columns)}
    primary_name, fallback_name = TABLE_KEY_COLUMNS[table_type]
    key_indices = (
        col_index.get(primary_name, -1),
        col_index.get(fallback_name, -1),
    )
    return _TablePlan(
        table_type=table_type,
        out_columns=out_columns,
        divider_idx=divider_idx,
        key_indices=key_indices,
        inputs=parsed_inputs,
    )


def _column_copy_pairs(
    out_columns: list[str],
    info: _InputHeader,
) -> tuple[tuple[int, int], ...]:
    """Map input cell indices to output column indices."""
    out_index = {name: idx for idx, name in enumerate(out_columns)}
    pairs: list[tuple[int, int]] = []
    for in_idx, name in enumerate(info.columns):
        if name == DIVIDER_COLUMN:
            continue
        pairs.append((out_index[name], in_idx))
    return tuple(pairs)


def _merge_one_table(
    plan: _TablePlan,
    output_dir: Path,
    public_ids: frozenset[str],
) -> tuple[dict[str, object], dict[str, int]]:
    """Stream all input TSVs for one type into a merged output table."""
    target = output_dir / f"{plan.table_type}.tsv"
    per_dataset: dict[str, int] = {}
    out_width = len(plan.out_columns)
    primary_idx, fallback_idx = plan.key_indices
    with ExitStack() as stack:
        writer = _MergedTsvWriter.open_merged(
            stack,
            target,
            plan.out_columns,
            plan.key_indices,
        )
        for info in plan.inputs:
            copy_pairs = _column_copy_pairs(plan.out_columns, info)
            expected_width = len(info.columns)
            is_public = info.source in public_ids
            row = [""] * out_width
            row[0] = info.source
            if plan.divider_idx >= 0:
                row[plan.divider_idx] = DIVIDER_VALUE
            count = 0
            with info.path.open(encoding="utf-8") as reader:
                reader.readline()
                for line in reader:
                    cells = split_tsv_line(line)
                    if len(cells) != expected_width:
                        msg = (
                            f"Expected {expected_width} columns, got "
                            f"{len(cells)} in {info.path}"
                        )
                        raise ValueError(msg)
                    for out_idx, in_idx in copy_pairs:
                        row[out_idx] = cells[in_idx]
                    key = (
                        row[primary_idx]
                        if primary_idx >= 0 and row[primary_idx]
                        else (row[fallback_idx] if fallback_idx >= 0 else "")
                    )
                    sampled = is_public and in_canary_sample(
                        key, SAMPLE_MODULUS
                    )
                    public = list(row) if is_public else None
                    writer.write_public(
                        tuple(row),
                        public,
                        sampled=sampled,
                        key=key,
                    )
                    count += 1
            per_dataset[info.source] = per_dataset.get(info.source, 0) + count
    entry: dict[str, object] = {
        **writer.summary(output_dir),
        "per_dataset": per_dataset,
    }
    return entry, per_dataset


@dataclass(frozen=True, slots=True)
class MergedSources(StageResult):
    """Summary of the merged Stage 00d tables."""

    tables: int
    sources: int
    records: int

    @staticmethod
    @atomic_stage(MergedSourcesOptions)
    def merge(
        options: MergedSourcesOptions | None = None,
    ) -> MergedSources:
        """Merge active Stage 00c tables into flat per-type tables."""
        t0 = time.perf_counter()
        opts = options if options is not None else MergedSourcesOptions()
        summary_path = prepare_output_dir(opts.output_dir)
        in_summary = cast(
            "dict[str, Any]",
            load_yaml(
                (opts.parsed_sources_dir / SUMMARY_FILENAME).read_text(
                    encoding="utf-8"
                )
            ),
        )
        available = in_summary["tables"]
        selected = (
            set(available) if opts.source_ids is None else opts.source_ids
        )
        SourceManifest.require_supported(selected)
        if opts.source_ids is not None:
            SourceManifest.select(opts.sources_dir, opts.source_ids)
        if missing := selected - available.keys():
            msg = f"Missing Stage 00c sources: {', '.join(sorted(missing))}"
            raise ValueError(msg)
        public_ids = SourceManifest.public_ids(opts.sources_dir)
        ordered_sources = sorted(selected)
        inputs_by_type: dict[str, list[tuple[str, Path]]] = {
            t: [] for t in TABLE_TYPES
        }
        for source in ordered_sources:
            _collect_source_tables(
                source,
                available[source],
                opts.parsed_sources_dir,
                inputs_by_type,
            )
        tables_summary: dict[str, object] = {}
        per_table: dict[str, int] = {}
        per_dataset_total: dict[str, int] = {}
        for table_type in TABLE_TYPES:
            raw_inputs = inputs_by_type[table_type]
            if not raw_inputs:
                continue
            plan = _plan_table(table_type, raw_inputs)
            entry, per_dataset = _merge_one_table(
                plan, opts.output_dir, public_ids
            )
            tables_summary[table_type] = entry
            table_rows = sum(per_dataset.values())
            per_table[table_type] = table_rows
            for source, count in per_dataset.items():
                per_dataset_total[source] = (
                    per_dataset_total.get(source, 0) + count
                )
        total_records = sum(per_table.values())
        write_summary_yaml(
            summary_path,
            {
                "stage": MERGED_SOURCES_DIRNAME,
                "description": (
                    "Stage 00d merged flat TSV tables (records.tsv,"
                    " affixes.tsv, relations.tsv) across Stage 00c"
                    " sources with a dataset provenance column and"
                    " DIVIDER only before remaining RAW columns."
                ),
                "tables": tables_summary,
                "stats": {
                    "per_table": per_table,
                    "per_dataset": dict(sorted(per_dataset_total.items())),
                    "total_records": total_records,
                },
            },
            public_keys=("stats",),
        )
        return MergedSources(
            summary_path=summary_path,
            tables=len(tables_summary),
            sources=len(ordered_sources),
            records=total_records,
            elapsed_seconds=round(time.perf_counter() - t0, 2),
        )
