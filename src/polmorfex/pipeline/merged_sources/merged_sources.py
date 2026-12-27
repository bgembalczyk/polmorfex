"""Class of the ``merged_sources`` stage."""

import tempfile
import time
from collections import defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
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
    AFFIX_TYPE_COLUMN,
    DATASET_COLUMN,
    DATASET_SEPARATOR,
    DERIVATION_TYPE,
    N_BUCKETS,
    PLURALE_TANTUM_COLUMN,
    PREFIX_DERIVATION_TYPE,
    PREFIX_LABEL,
    RELATED_TYPE,
    SINGULARE_TANTUM_COLUMN,
    SKIP_SUMMARY_KEYS,
    SUFFIX_DERIVATION_TYPE,
    SUFFIX_LABEL,
    TABLE_GROUP_COLUMNS,
    TABLE_INPUT_SCHEMAS,
    TABLE_KEY_COLUMNS,
    TABLE_SCHEMAS,
    TABLE_TYPES,
    TANTUM_COLUMN,
)
from polmorfex.pipeline.merged_sources.dataclasses import MergedSourcesOptions
from polmorfex.pipeline.merged_sources.deduplication import (
    Candidate,
    DedupSpec,
    DedupStats,
    bucket_index,
    build_dedup_spec,
    deduplicate_group,
    subsume_undirected_relations,
)
from polmorfex.pipeline.parsed_sources.constants import DIVIDER_COLUMN
from polmorfex.pipeline.stage_result import StageResult
from polmorfex.sources import SourceManifest

if TYPE_CHECKING:
    from collections.abc import Sequence

_BUCKET_BUFFER_BYTES = 65536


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


@dataclass(frozen=True, slots=True)
class _TablePlan:
    table_type: str
    out_columns: list[str]
    key_indices: tuple[int, int]
    group_indices: tuple[int, int]
    dedup_spec: DedupSpec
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
    else:
        norm_cols = header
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
    )


def _plan_table(
    table_type: str,
    raw_inputs: list[tuple[str, Path]],
) -> _TablePlan:
    """Build output column and dedup plans for one merged table type."""
    canonical_in = TABLE_INPUT_SCHEMAS[table_type]
    canonical_in_set = frozenset(canonical_in)
    canonical_out = TABLE_SCHEMAS[table_type]
    parsed_inputs: list[_InputHeader] = []
    seen_norm: set[str] = set()
    for source, path in raw_inputs:
        info = _read_header(table_type, source, path, canonical_in_set)
        parsed_inputs.append(info)
        seen_norm.update(info.norm_cols)
    if table_type == "records":
        has_tantum = (
            PLURALE_TANTUM_COLUMN in seen_norm
            or SINGULARE_TANTUM_COLUMN in seen_norm
        )
        out_norm = [
            col
            for col in canonical_out
            if (has_tantum if col == TANTUM_COLUMN else col in seen_norm)
        ]
    elif table_type == "relations":
        has_affix_type = "affix" in seen_norm and "relation_type" in seen_norm
        out_norm = [
            col
            for col in canonical_out
            if (
                has_affix_type
                if col == AFFIX_TYPE_COLUMN
                else col in seen_norm
            )
        ]
    else:
        out_norm = [col for col in canonical_out if col in seen_norm]
    out_columns = [DATASET_COLUMN, *out_norm]
    col_index = {name: idx for idx, name in enumerate(out_columns)}
    payload_index = {name: idx for idx, name in enumerate(out_norm)}
    primary_name, fallback_name = TABLE_KEY_COLUMNS[table_type]
    key_indices = (
        col_index.get(primary_name, -1),
        col_index.get(fallback_name, -1),
    )
    first_group, second_group = TABLE_GROUP_COLUMNS[table_type]
    group_indices = (
        payload_index.get(first_group, -1),
        payload_index.get(second_group, -1),
    )
    return _TablePlan(
        table_type=table_type,
        out_columns=out_columns,
        key_indices=key_indices,
        group_indices=group_indices,
        dedup_spec=build_dedup_spec(table_type, out_norm),
        inputs=parsed_inputs,
    )


def _column_copy_pairs(
    out_columns: list[str],
    info: _InputHeader,
) -> tuple[tuple[int, int], ...]:
    """Map normalized input cell indices to output column indices."""
    out_index = {name: idx for idx, name in enumerate(out_columns)}
    return tuple(
        (out_index[name], in_idx)
        for in_idx, name in enumerate(info.norm_cols)
        if name in out_index
    )


def _tantum_indices(
    out_columns: list[str],
    info: _InputHeader,
) -> tuple[int, int, int]:
    """Return ``(out_idx, plurale_in_idx, singulare_in_idx)``."""
    if TANTUM_COLUMN not in out_columns:
        return (-1, -1, -1)
    in_index = {name: idx for idx, name in enumerate(info.norm_cols)}
    return (
        out_columns.index(TANTUM_COLUMN),
        in_index.get(PLURALE_TANTUM_COLUMN, -1),
        in_index.get(SINGULARE_TANTUM_COLUMN, -1),
    )


def _extract_tantum(
    cells: Sequence[str],
    pt_in_idx: int,
    st_in_idx: int,
    path: Path,
) -> str:
    """Merge plurale/singulare tantum cells into one value."""
    pt_val = cells[pt_in_idx] if pt_in_idx >= 0 else ""
    st_val = cells[st_in_idx] if st_in_idx >= 0 else ""
    if pt_val and st_val and pt_val != st_val:
        msg = f"Conflicting tantum values {pt_val!r} and {st_val!r} in {path}"
        raise ValueError(msg)
    return pt_val or st_val


def _project_relation_row(
    row: list[str],
    out_index: dict[str, int],
) -> None:
    """Split ``affix_type`` and canonicalize undirected ``pokrewne``."""
    rel_idx = out_index.get("relation_type", -1)
    if rel_idx < 0:
        return
    affix_type_idx = out_index.get(AFFIX_TYPE_COLUMN, -1)
    rel_val = row[rel_idx]
    if affix_type_idx >= 0:
        if rel_val == SUFFIX_DERIVATION_TYPE:
            row[rel_idx] = DERIVATION_TYPE
            row[affix_type_idx] = SUFFIX_LABEL
        elif rel_val == PREFIX_DERIVATION_TYPE:
            row[rel_idx] = DERIVATION_TYPE
            row[affix_type_idx] = PREFIX_LABEL
    if rel_val == RELATED_TYPE:
        src_idx = out_index.get("source", -1)
        tgt_idx = out_index.get("target", -1)
        if src_idx >= 0 and tgt_idx >= 0 and row[src_idx] > row[tgt_idx]:
            row[src_idx], row[tgt_idx] = row[tgt_idx], row[src_idx]
            sp_idx = out_index.get("source_pos", -1)
            tp_idx = out_index.get("target_pos", -1)
            if sp_idx >= 0 and tp_idx >= 0:
                row[sp_idx], row[tp_idx] = row[tp_idx], row[sp_idx]


@dataclass(slots=True)
class _MergeState:
    plan: _TablePlan
    writer: _MergedTsvWriter
    public_ids: frozenset[str]
    input_per_dataset: dict[str, int]
    per_dataset: dict[str, int]
    stats: DedupStats


def _write_candidate(state: _MergeState, candidate: Candidate) -> None:
    """Emit one deduplicated candidate with sample isolation."""
    datasets = candidate.datasets
    for ds in datasets:
        state.per_dataset[ds] = state.per_dataset.get(ds, 0) + 1
    full_row = (DATASET_SEPARATOR.join(sorted(datasets)), *candidate.payload)
    key = _extract_key(full_row, state.plan.key_indices)
    if not candidate.private_only_cols:
        public_datasets = sorted(d for d in datasets if d in state.public_ids)
        if public_datasets:
            public = [
                DATASET_SEPARATOR.join(public_datasets),
                *candidate.payload,
            ]
            sampled = in_canary_sample(key, SAMPLE_MODULUS)
            state.writer.write_public(
                full_row, public, sampled=sampled, key=key
            )
            return
    state.writer.write_public(full_row, None, sampled=False, key=key)


def _write_singleton(
    state: _MergeState,
    source: str,
    payload: tuple[str, ...],
) -> None:
    """Fast path emitting a single-row group without Candidate alloc."""
    state.per_dataset[source] = state.per_dataset.get(source, 0) + 1
    full_row = (source, *payload)
    key = _extract_key(full_row, state.plan.key_indices)
    if source in state.public_ids:
        sampled = in_canary_sample(key, SAMPLE_MODULUS)
        state.writer.write_public(
            full_row, list(full_row), sampled=sampled, key=key
        )
        return
    state.writer.write_public(full_row, None, sampled=False, key=key)


def _emit_groups(
    state: _MergeState,
    groups: dict[tuple[str, str], list[tuple[str, tuple[str, ...]]]],
) -> None:
    """Deduplicate and emit grouped rows in sorted key order."""
    spec = state.plan.dedup_spec
    if spec.table_type == "relations":
        subsume_undirected_relations(groups, spec, state.stats)
    for group_key in sorted(groups):
        raw_rows = groups[group_key]
        if not raw_rows:
            continue
        if len(raw_rows) == 1:
            source, payload = raw_rows[0]
            _write_singleton(state, source, payload)
            continue
        for candidate in deduplicate_group(
            group_key, raw_rows, spec, state.public_ids, state.stats
        ):
            _write_candidate(state, candidate)


def _merge_in_memory(state: _MergeState) -> None:
    """Group and deduplicate smaller tables entirely in memory."""
    groups: dict[tuple[str, str], list[tuple[str, tuple[str, ...]]]] = (
        defaultdict(list)
    )
    out_width = len(state.plan.out_columns)
    out_index = {name: idx for idx, name in enumerate(state.plan.out_columns)}
    is_relations = state.plan.table_type == "relations"
    g1_idx, g2_idx = state.plan.group_indices
    for info in state.plan.inputs:
        copy_pairs = _column_copy_pairs(state.plan.out_columns, info)
        expected_width = len(info.columns)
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
                row = [""] * out_width
                row[0] = info.source
                for out_idx, in_idx in copy_pairs:
                    row[out_idx] = cells[in_idx]
                if is_relations:
                    _project_relation_row(row, out_index)
                payload = tuple(row[1:])
                first = payload[g1_idx] if g1_idx >= 0 else ""
                second = payload[g2_idx] if g2_idx >= 0 else ""
                groups[first, second].append((info.source, payload))
                count += 1
        state.input_per_dataset[info.source] = (
            state.input_per_dataset.get(info.source, 0) + count
        )
    _emit_groups(state, groups)


def _merge_bucketed(state: _MergeState) -> None:
    """Partition large tables into deterministic hash buckets."""
    out_width = len(state.plan.out_columns)
    g1_idx, g2_idx = state.plan.group_indices
    p_g1 = g1_idx + 1 if g1_idx >= 0 else -1
    p_g2 = g2_idx + 1 if g2_idx >= 0 else -1
    with tempfile.TemporaryDirectory(prefix="polmorfex_00d_") as tmp_name:
        tmp_dir = Path(tmp_name)
        bucket_paths = [
            tmp_dir / f"bucket_{i:03d}.tsv" for i in range(N_BUCKETS)
        ]
        with ExitStack() as bucket_stack:
            handles = [
                bucket_stack.enter_context(
                    path.open(
                        "w",
                        encoding="utf-8",
                        buffering=_BUCKET_BUFFER_BYTES,
                    )
                )
                for path in bucket_paths
            ]
            for info in state.plan.inputs:
                copy_pairs = _column_copy_pairs(state.plan.out_columns, info)
                t_out, pt_in, st_in = _tantum_indices(
                    state.plan.out_columns, info
                )
                has_tantum = t_out >= 0 and (pt_in >= 0 or st_in >= 0)
                expected_width = len(info.columns)
                row = [""] * out_width
                row[0] = info.source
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
                        if has_tantum:
                            row[t_out] = _extract_tantum(
                                cells, pt_in, st_in, info.path
                            )
                        first = row[p_g1] if p_g1 >= 0 else ""
                        second = row[p_g2] if p_g2 >= 0 else ""
                        b_idx = bucket_index(first, second, N_BUCKETS)
                        handles[b_idx].write("\t".join(row) + "\n")
                        count += 1
                state.input_per_dataset[info.source] = (
                    state.input_per_dataset.get(info.source, 0) + count
                )
        for path in bucket_paths:
            if path.stat().st_size == 0:
                continue
            groups: dict[
                tuple[str, str], list[tuple[str, tuple[str, ...]]]
            ] = defaultdict(list)
            with path.open(encoding="utf-8") as reader:
                for line in reader:
                    cells = split_tsv_line(line)
                    source = cells[0]
                    payload = tuple(cells[1:])
                    first = payload[g1_idx] if g1_idx >= 0 else ""
                    second = payload[g2_idx] if g2_idx >= 0 else ""
                    groups[first, second].append((source, payload))
            _emit_groups(state, groups)
            groups.clear()


def _merge_one_table(
    plan: _TablePlan,
    output_dir: Path,
    public_ids: frozenset[str],
) -> tuple[dict[str, object], int, int, DedupStats]:
    """Merge and deduplicate all inputs for one table type."""
    target = output_dir / f"{plan.table_type}.tsv"
    with ExitStack() as stack:
        writer = _MergedTsvWriter.open_merged(
            stack,
            target,
            plan.out_columns,
            plan.key_indices,
        )
        state = _MergeState(
            plan=plan,
            writer=writer,
            public_ids=public_ids,
            input_per_dataset={},
            per_dataset={},
            stats=DedupStats(),
        )
        if plan.table_type == "records":
            _merge_bucketed(state)
        else:
            _merge_in_memory(state)
    input_rows = sum(state.input_per_dataset.values())
    output_rows = state.writer.rows
    entry: dict[str, object] = {
        **state.writer.summary(output_dir),
        "input_rows": input_rows,
        "input_per_dataset": dict(sorted(state.input_per_dataset.items())),
        "per_dataset": dict(sorted(state.per_dataset.items())),
        "dedup": state.stats.to_dict(),
    }
    return entry, input_rows, output_rows, state.stats


def _accumulate_dataset_counts(
    target: dict[str, int],
    counts: object,
) -> None:
    """Add per-dataset counts from a table summary dict."""
    if not isinstance(counts, dict):
        return
    for source, count in counts.items():
        if isinstance(source, str) and isinstance(count, int):
            target[source] = target.get(source, 0) + count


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
        """Merge and deduplicate active Stage 00c tables."""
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
        input_per_table: dict[str, int] = {}
        per_table: dict[str, int] = {}
        per_dataset_total: dict[str, int] = {}
        agg_dedup = DedupStats()
        for table_type in TABLE_TYPES:
            raw_inputs = inputs_by_type[table_type]
            if not raw_inputs:
                continue
            plan = _plan_table(table_type, raw_inputs)
            entry, in_rows, out_rows, table_stats = _merge_one_table(
                plan, opts.output_dir, public_ids
            )
            tables_summary[table_type] = entry
            input_per_table[table_type] = in_rows
            per_table[table_type] = out_rows
            agg_dedup.add(table_stats)
            _accumulate_dataset_counts(per_dataset_total, entry["per_dataset"])
        total_input_records = sum(input_per_table.values())
        total_records = sum(per_table.values())
        write_summary_yaml(
            summary_path,
            {
                "stage": MERGED_SOURCES_DIRNAME,
                "description": (
                    "Stage 00d merged flat TSV tables (records.tsv,"
                    " affixes.tsv, relations.tsv) across Stage 00c"
                    " sources with deterministic lossless deduplication"
                    " (Levels 1-4, including | syncretism folding), a"
                    " dataset provenance column, and normalized columns"
                    " only."
                ),
                "tables": tables_summary,
                "stats": {
                    "input_per_table": input_per_table,
                    "per_table": per_table,
                    "per_dataset": dict(sorted(per_dataset_total.items())),
                    "total_input_records": total_input_records,
                    "total_records": total_records,
                    "dedup": agg_dedup.to_dict(),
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
