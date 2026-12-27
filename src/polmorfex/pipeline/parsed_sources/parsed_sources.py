"""Class of the ``parsed_sources`` stage."""

import shutil
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import IO, Any, cast

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import (
    atomic_stage,
    load_yaml,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.paths import PARSED_SOURCES_DIRNAME, SUMMARY_FILENAME
from polmorfex.pipeline.parsed_sources.constants import (
    COPIED_SOURCE_TABLES,
    COPIED_SOURCES,
    DIVIDER_COLUMN,
    DIVIDER_NORM_COLUMN,
    DIVIDER_NORM_VALUE,
    DIVIDER_RAW_COLUMN,
    DIVIDER_RAW_VALUE,
    DIVIDER_VALUE,
    DROPPED_TABLE_COLUMNS,
    NORMALIZED_COLUMNS,
    TABLE_DIVIDERS,
    TABLE_SOURCE_COLUMNS,
)
from polmorfex.pipeline.parsed_sources.dataclasses import ParsedSourcesOptions
from polmorfex.pipeline.parsed_sources.normalization import (
    DeferRowError,
    TableContext,
    build_raw_rewriter,
    build_table_normalizer,
    split_ctag_columns,
)
from polmorfex.pipeline.source_table_result import SourceTableResult
from polmorfex.sources import SourceManifest


def _column_plan(
    header: list[str],
    dropped: frozenset[str],
    front: tuple[str, ...] | None,
    rel: str,
) -> tuple[list[str], list[int]]:
    """Return output header and kept raw column indices."""
    index_by_name = {
        name: i for i, name in enumerate(header) if name not in dropped
    }
    if front is None:
        return (
            [header[i] for i in index_by_name.values()],
            list(index_by_name.values()),
        )
    if missing := [name for name in front if name not in index_by_name]:
        names = ", ".join(missing)
        msg = (
            f"Missing source column(s) before {DIVIDER_COLUMN} "
            f"in {rel}: {names}"
        )
        raise ValueError(msg)
    front_set = set(front)
    rest_idx = [
        i for name, i in index_by_name.items() if name not in front_set
    ]
    out_header = [
        *NORMALIZED_COLUMNS,
        DIVIDER_COLUMN,
        *(header[i] for i in rest_idx),
    ]
    return out_header, rest_idx


class _DeferredWriter:
    """Lazily write corrupted raw rows to ``deferred/<rel>``."""

    def __init__(
        self, dst_root: Path, rel: str, raw_header: list[str]
    ) -> None:
        self._path = dst_root / "deferred" / rel
        self.header = raw_header
        self._handle: IO[str] | None = None
        self.count = 0

    def write(self, cells: list[str], exc: DeferRowError) -> None:
        if self._handle is None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._handle = self._path.open("w", encoding="utf-8", newline="\n")
            self._handle.write(
                "\t".join([*self.header, "defer_reason", "defer_columns"])
                + "\n"
            )
        self._handle.write("\t".join([*cells, exc.reason, exc.columns]) + "\n")
        self.count += 1

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None


@dataclass(frozen=True, slots=True)
class _FileOutcome:
    size: int
    rows: int
    deferred: int
    norm_idx: list[int] | None


def _split_source_raw(
    raw_header: list[str],
    raw_idx: list[int],
    source_cols: tuple[str, ...],
    rel: str,
) -> tuple[list[int], list[int]]:
    """Split remaining indices into ``SOURCE`` and ``RAW`` lists."""
    by_name = {raw_header[i]: i for i in raw_idx}
    if missing := [col for col in source_cols if col not in by_name]:
        msg = f"Missing SOURCE column(s) in {rel}: {', '.join(missing)}"
        raise ValueError(msg)
    source_set = set(source_cols)
    source_idx = [by_name[col] for col in source_cols]
    rest_idx = [i for i in raw_idx if raw_header[i] not in source_set]
    return source_idx, rest_idx


def _raw_header_tail(
    raw_header: list[str],
    raw_idx: list[int],
    source_cols: tuple[str, ...],
    rel: str,
) -> list[str]:
    if not source_cols:
        return [DIVIDER_COLUMN, *(raw_header[i] for i in raw_idx)]
    source_idx, rest_idx = _split_source_raw(
        raw_header, raw_idx, source_cols, rel
    )
    return [
        DIVIDER_NORM_COLUMN,
        *(raw_header[i] for i in source_idx),
        DIVIDER_RAW_COLUMN,
        *(raw_header[i] for i in rest_idx),
    ]


def _prune_empty_norm_cols(
    tmp_path: Path,
    target: Path,
    out_header: list[str],
    kept_norm_idx: list[int],
) -> None:
    """Rewrite ``tmp_path`` into ``target`` without empty norm cols."""
    div_idx = len(NORMALIZED_COLUMNS)
    pruned_header = [
        *(NORMALIZED_COLUMNS[i] for i in kept_norm_idx),
        *out_header[div_idx:],
    ]
    with (
        tmp_path.open(encoding="utf-8") as reader,
        target.open("w", encoding="utf-8", newline="\n") as writer,
    ):
        reader.readline()
        writer.write("\t".join(pruned_header) + "\n")
        for line in reader:
            cells = split_tsv_line(line)
            out_cells = [
                *(cells[i] for i in kept_norm_idx),
                *cells[div_idx:],
            ]
            writer.write("\t".join(out_cells) + "\n")
    tmp_path.unlink()


def _format_tail(
    raw_cells: list[str],
    raw_idx: list[int],
    source_idx: list[int],
    rest_idx: list[int],
) -> str:
    if not source_idx:
        raw_part = (
            "\t" + "\t".join(raw_cells[i] for i in raw_idx) if raw_idx else ""
        )
        return f"\t{DIVIDER_VALUE}{raw_part}\n"
    src_part = "\t".join(raw_cells[i] for i in source_idx)
    rest_part = (
        "\t" + "\t".join(raw_cells[i] for i in rest_idx) if rest_idx else ""
    )
    return (
        f"\t{DIVIDER_NORM_VALUE}\t{src_part}\t{DIVIDER_RAW_VALUE}{rest_part}\n"
    )


def _normalize_stream(
    reader: IO[str],
    writer: IO[str],
    ctx: TableContext,
    raw_idx: list[int],
    deferred: _DeferredWriter,
) -> tuple[int, list[bool]]:
    """Stream unique rows; track active norm cols and defer bad ones."""
    norm = build_table_normalizer(ctx, deferred.header)
    rewrite_raw = build_raw_rewriter(ctx, deferred.header)
    source_cols = TABLE_SOURCE_COLUMNS.get((ctx.source, ctx.filename), ())
    source_idx, rest_idx = (
        _split_source_raw(deferred.header, raw_idx, source_cols, ctx.rel)
        if source_cols
        else ([], raw_idx)
    )
    seen: set[str] = set()
    active = [False] * len(NORMALIZED_COLUMNS)
    row_count = 0
    for line in reader:
        cells = split_tsv_line(line)
        try:
            expanded = norm(cells)
        except DeferRowError as exc:
            deferred.write(cells, exc)
            continue
        raw_cells = rewrite_raw(cells) if rewrite_raw is not None else cells
        tail = _format_tail(raw_cells, raw_idx, source_idx, rest_idx)
        for form, lemma, pos, ctag in expanded:
            feat_cols = split_ctag_columns(ctag)
            out_line = f"{form}\t{lemma}\t{pos}\t{feat_cols}{tail}"
            if out_line in seen:
                continue
            seen.add(out_line)
            if form:
                active[0] = True
            if lemma:
                active[1] = True
            if pos:
                active[2] = True
            for offset, val in enumerate(feat_cols.split("\t"), 3):
                if val:
                    active[offset] = True
            writer.write(out_line)
            row_count += 1
    return row_count, active


def _copy_file(
    ctx: TableContext,
    dst_root: Path,
    dropped: frozenset[str] = frozenset(),
    front: tuple[str, ...] | None = None,
    *,
    forced_norm_idx: list[int] | None = None,
) -> _FileOutcome:
    """Copy or normalize TSV and drop empty normalized columns."""
    src = ctx.src_root / ctx.rel
    target = dst_root / ctx.rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if not dropped and front is None:
        shutil.copy2(src, target)
        with src.open(encoding="utf-8") as fh:
            rows = max(0, sum(1 for _ in fh) - 1)
        return _FileOutcome(target.stat().st_size, rows, 0, None)
    write_path = (
        target.with_suffix(f"{target.suffix}.tmp")
        if front is not None
        else target
    )
    kept_norm_idx: list[int] | None = None
    with (
        src.open(encoding="utf-8") as reader,
        write_path.open("w", encoding="utf-8", newline="\n") as writer,
    ):
        first = reader.readline()
        if not first:
            if write_path != target:
                write_path.replace(target)
            return _FileOutcome(0, 0, 0, None)
        raw_header = split_tsv_line(first)
        out_header, raw_idx = _column_plan(raw_header, dropped, front, ctx.rel)
        source_cols = TABLE_SOURCE_COLUMNS.get((ctx.source, ctx.filename), ())
        if front is not None and source_cols:
            out_header = [
                *NORMALIZED_COLUMNS,
                *_raw_header_tail(raw_header, raw_idx, source_cols, ctx.rel),
            ]
        writer.write("\t".join(out_header) + "\n")
        if front is None:
            row_count = sum(
                writer.write(
                    "\t".join(split_tsv_line(line)[i] for i in raw_idx) + "\n"
                )
                > 0
                for line in reader
            )
            deferred_count = 0
        else:
            deferred = _DeferredWriter(dst_root, ctx.rel, raw_header)
            try:
                row_count, active = _normalize_stream(
                    reader, writer, ctx, raw_idx, deferred
                )
            finally:
                deferred.close()
            deferred_count = deferred.count
            kept_norm_idx = (
                forced_norm_idx
                if forced_norm_idx is not None
                else [i for i, is_on in enumerate(active) if is_on]
            )
    if front is not None and kept_norm_idx is not None:
        if len(kept_norm_idx) == len(NORMALIZED_COLUMNS):
            write_path.replace(target)
        else:
            _prune_empty_norm_cols(
                write_path, target, out_header, kept_norm_idx
            )
    return _FileOutcome(
        target.stat().st_size, row_count, deferred_count, kept_norm_idx
    )


def _update_columns(
    entry: dict[str, Any],
    dropped: frozenset[str],
    front: tuple[str, ...] | None,
    outcome: _FileOutcome,
    source_cols: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Update ``bytes``, ``rows``, and columns in a summary entry."""
    size, rows = outcome.size, outcome.rows
    updated = {**entry, "bytes": size, "rows": rows}
    excluded = dropped | set(front) if front is not None and size else dropped
    if isinstance(cols := entry.get("columns"), list):
        filtered = [col for col in cols if col not in excluded]
        if front is not None and size:
            norm_cols = (
                [NORMALIZED_COLUMNS[i] for i in outcome.norm_idx]
                if outcome.norm_idx is not None
                else list(NORMALIZED_COLUMNS)
            )
            if source_cols:
                src_set = set(source_cols)
                src_keep = [c for c in source_cols if c in filtered]
                rest = [c for c in filtered if c not in src_set]
                tail_cols = [
                    DIVIDER_NORM_COLUMN,
                    *src_keep,
                    DIVIDER_RAW_COLUMN,
                    *rest,
                ]
            else:
                tail_cols = [DIVIDER_COLUMN, *filtered]
            updated["columns"] = [*norm_cols, *tail_cols]
        else:
            updated["columns"] = filtered
    if isinstance(jcols := entry.get("json_columns"), list):
        updated["json_columns"] = [col for col in jcols if col not in excluded]
    return updated


def _is_kept_path(path: str, allowed_files: frozenset[str] | None) -> bool:
    """Return whether a Stage 00b relative path should be copied."""
    if path.startswith("deferred/"):
        return False
    if allowed_files is None:
        return True
    return PurePosixPath(path).name in allowed_files


def _copy_sample(
    ctx: TableContext | None,
    dst_root: Path,
    sample: dict[str, Any],
    spec: tuple[frozenset[str], tuple[str, ...] | None, list[int] | None],
) -> dict[str, Any]:
    """Copy or normalize a ``sample_file`` entry when present."""
    dropped, front, kept_norm_idx = spec
    if ctx is not None and isinstance(sample_path := sample.get("path"), str):
        sample_ctx = TableContext(
            src_root=ctx.src_root,
            source=ctx.source,
            filename=ctx.filename,
            rel=sample_path,
            full_path=ctx.full_path,
        )
        outcome = _copy_file(
            sample_ctx,
            dst_root,
            dropped,
            front,
            forced_norm_idx=kept_norm_idx,
        )
        if dropped or front is not None:
            scols = TABLE_SOURCE_COLUMNS.get((ctx.source, ctx.filename), ())
            return _update_columns(sample, dropped, front, outcome, scols)
    return sample


def _copy_own_file(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
    source: str,
) -> tuple[frozenset[str], tuple[str, ...] | None, TableContext, _FileOutcome]:
    """Copy or normalize a node's own file and return metadata."""
    raw_path = node["path"]
    filename = PurePosixPath(raw_path).name
    key = (source, filename)
    dropped = DROPPED_TABLE_COLUMNS.get(key, frozenset())
    front = TABLE_DIVIDERS.get(key)
    ctx = TableContext(
        src_root=src_root,
        source=source,
        filename=filename,
        rel=raw_path,
        full_path=src_root / raw_path,
    )
    outcome = _copy_file(ctx, dst_root, dropped, front)
    return dropped, front, ctx, outcome


def _attach_deferred(
    copied: dict[str, Any],
    dst_root: Path,
    ctx: TableContext | None,
    deferred_rows: int,
) -> None:
    if deferred_rows and ctx is not None:
        deferred_path = dst_root / "deferred" / ctx.rel
        copied["deferred_file"] = {
            "path": f"deferred/{ctx.rel}",
            "rows": deferred_rows,
            "bytes": deferred_path.stat().st_size,
        }


def _copy_node(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
    *,
    source: str,
    allowed_files: frozenset[str] | None = None,
) -> tuple[dict[str, Any] | None, int]:
    """Copy or normalize non-deferred Stage 00b files under ``node``."""
    raw_path = node.get("path")
    has_path = isinstance(raw_path, str)
    keep_own = not isinstance(raw_path, str) or _is_kept_path(
        raw_path, allowed_files
    )
    dropped: frozenset[str]
    front: tuple[str, ...] | None
    ctx: TableContext | None
    if has_path and keep_own:
        dropped, front, ctx, outcome = _copy_own_file(
            src_root, dst_root, node, source
        )
    else:
        dropped, front, ctx = frozenset(), None, None
        outcome = _FileOutcome(0, 0, 0, None)
    rows = outcome.rows
    copied: dict[str, Any] = {}
    for key, value in node.items():
        if key.startswith("deferred_"):
            continue
        if key == "sample_file" and isinstance(value, dict):
            if keep_own:
                copied[key] = _copy_sample(
                    ctx, dst_root, value, (dropped, front, outcome.norm_idx)
                )
        elif isinstance(value, dict):
            child, child_rows = _copy_node(
                src_root,
                dst_root,
                value,
                source=source,
                allowed_files=allowed_files,
            )
            if child is not None:
                copied[key] = child
                rows += 0 if has_path else child_rows
        elif keep_own:
            copied[key] = value
    if not copied:
        return None, 0
    _attach_deferred(copied, dst_root, ctx, outcome.deferred)
    final_outcome = _FileOutcome(
        outcome.size, rows, outcome.deferred, outcome.norm_idx
    )
    scols = (
        TABLE_SOURCE_COLUMNS.get((ctx.source, ctx.filename), ())
        if ctx is not None
        else ()
    )
    return (
        (_update_columns(copied, dropped, front, final_outcome, scols), rows)
        if dropped or front is not None
        else (copied, rows)
    )


@dataclass(frozen=True, slots=True)
class ParsedSources(SourceTableResult):
    """Summary of the parsed source exports."""

    @staticmethod
    @atomic_stage(ParsedSourcesOptions)
    def parse(
        options: ParsedSourcesOptions | None = None,
    ) -> ParsedSources:
        """Normalize Stage 00b tables into Stage 00c TSV outputs."""
        t0 = time.perf_counter()
        opts = options if options is not None else ParsedSourcesOptions()
        summary_path = prepare_output_dir(opts.output_dir)
        summary = cast(
            "dict[str, Any]",
            load_yaml(
                (opts.source_words_dir / SUMMARY_FILENAME).read_text(
                    encoding="utf-8"
                )
            ),
        )
        available = summary["tables"]
        selected = (
            set(available) if opts.source_ids is None else opts.source_ids
        )
        SourceManifest.require_supported(selected)
        if opts.source_ids is not None:
            SourceManifest.select(opts.sources_dir, opts.source_ids)
        if missing := selected - available.keys():
            msg = f"Missing Stage 00b sources: {', '.join(sorted(missing))}"
            raise ValueError(msg)
        tables: dict[str, dict[str, Any]] = {}
        counts: dict[str, int] = {}
        enabled = COPIED_SOURCES | COPIED_SOURCE_TABLES.keys()
        for source in sorted(selected & enabled):
            allowed = COPIED_SOURCE_TABLES.get(source)
            copied, rows = _copy_node(
                opts.source_words_dir,
                opts.output_dir,
                available[source],
                source=source,
                allowed_files=allowed,
            )
            if copied is not None:
                tables[source] = copied
                counts[source] = rows
        write_summary_yaml(
            summary_path,
            {
                "stage": PARSED_SOURCES_DIRNAME,
                "description": (
                    "Stage 00c normalized TSV tables with form, lemma, pos,"
                    " 9 Polish morphological columns, DIVIDER, and remaining"
                    " RAW columns."
                ),
                "tables": tables,
                "stats": {
                    "per_source": counts,
                    "total_records": sum(counts.values()),
                },
            },
            public_keys=("stats",),
        )
        return ParsedSources(
            summary_path=summary_path,
            sources=len(tables),
            records=sum(counts.values()),
            elapsed_seconds=round(time.perf_counter() - t0, 2),
        )
