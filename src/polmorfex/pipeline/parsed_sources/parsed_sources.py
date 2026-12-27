"""Class of the ``parsed_sources`` stage."""

import shutil
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, cast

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
    DIVIDER_NORM_COLUMN,
    DIVIDER_NORM_VALUE,
    DIVIDER_RAW_COLUMN,
    DIVIDER_RAW_VALUE,
    DROPPED_TABLE_COLUMNS,
    NORMALIZED_COLUMNS,
    TABLE_DIVIDERS,
)
from polmorfex.pipeline.parsed_sources.dataclasses import ParsedSourcesOptions
from polmorfex.pipeline.parsed_sources.normalization import (
    TableContext,
    build_table_normalizer,
)
from polmorfex.pipeline.source_table_result import SourceTableResult
from polmorfex.sources import SourceManifest


def _column_plan(
    header: list[str],
    dropped: frozenset[str],
    front: tuple[str, ...] | None,
    rel: str,
) -> tuple[list[str], list[int], list[int]]:
    """Return output header, SRC indices, and RAW indices."""
    index_by_name = {
        name: i for i, name in enumerate(header) if name not in dropped
    }
    if front is None:
        return (
            [header[i] for i in index_by_name.values()],
            list(index_by_name.values()),
            [],
        )
    if missing := [name for name in front if name not in index_by_name]:
        names = ", ".join(missing)
        msg = (
            f"Missing column(s) between {DIVIDER_NORM_COLUMN} and "
            f"{DIVIDER_RAW_COLUMN} in {rel}: {names}"
        )
        raise ValueError(msg)
    front_set = set(front)
    front_idx = [index_by_name[name] for name in front]
    rest_idx = [
        i for name, i in index_by_name.items() if name not in front_set
    ]
    out_header = [
        *NORMALIZED_COLUMNS,
        DIVIDER_NORM_COLUMN,
        *(header[i] for i in front_idx),
        DIVIDER_RAW_COLUMN,
        *(header[i] for i in rest_idx),
    ]
    return out_header, front_idx, rest_idx


def _copy_file(
    ctx: TableContext,
    dst_root: Path,
    dropped: frozenset[str] = frozenset(),
    front: tuple[str, ...] | None = None,
) -> tuple[int, int]:
    """Copy or normalize one TSV file; return ``(bytes, rows)``."""
    src = ctx.src_root / ctx.rel
    target = dst_root / ctx.rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if not dropped and front is None:
        shutil.copy2(src, target)
        with src.open(encoding="utf-8") as fh:
            rows = max(0, sum(1 for _ in fh) - 1)
        return target.stat().st_size, rows
    with (
        src.open(encoding="utf-8") as reader,
        target.open("w", encoding="utf-8", newline="\n") as writer,
    ):
        first = reader.readline()
        if not first:
            return 0, 0
        raw_header = split_tsv_line(first)
        out_header, front_idx, rest_idx = _column_plan(
            raw_header, dropped, front, ctx.rel
        )
        writer.write("\t".join(out_header) + "\n")
        row_count = 0
        if front is None:
            for line in reader:
                cells = split_tsv_line(line)
                writer.write("\t".join(cells[i] for i in front_idx) + "\n")
                row_count += 1
        else:
            norm = build_table_normalizer(ctx, raw_header)
            prefix = f"\t{DIVIDER_NORM_VALUE}\t"
            raw_sep = f"\t{DIVIDER_RAW_VALUE}"
            for line in reader:
                cells = split_tsv_line(line)
                src_part = "\t".join(cells[i] for i in front_idx)
                raw_part = (
                    "\t" + "\t".join(cells[i] for i in rest_idx)
                    if rest_idx
                    else ""
                )
                tail = f"{prefix}{src_part}{raw_sep}{raw_part}\n"
                for form, lemma, pos, ctag in norm(cells):
                    writer.write(f"{form}\t{lemma}\t{pos}\t{ctag}{tail}")
                    row_count += 1
    return target.stat().st_size, row_count


def _update_columns(
    entry: dict[str, Any],
    dropped: frozenset[str],
    front: tuple[str, ...] | None,
    size: int,
    rows: int,
) -> dict[str, Any]:
    """Update ``bytes``, ``rows``, and columns in a summary entry."""
    updated = {**entry, "bytes": size, "rows": rows}
    if isinstance(cols := entry.get("columns"), list):
        filtered = [col for col in cols if col not in dropped]
        if front is not None and size:
            front_set = set(front)
            present = [col for col in front if col in filtered]
            rest = [col for col in filtered if col not in front_set]
            updated["columns"] = [
                *NORMALIZED_COLUMNS,
                DIVIDER_NORM_COLUMN,
                *present,
                DIVIDER_RAW_COLUMN,
                *rest,
            ]
        else:
            updated["columns"] = filtered
    if isinstance(jcols := entry.get("json_columns"), list):
        updated["json_columns"] = [col for col in jcols if col not in dropped]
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
    dropped: frozenset[str],
    front: tuple[str, ...] | None,
) -> dict[str, Any]:
    """Copy or normalize a ``sample_file`` entry when present."""
    if ctx is not None and isinstance(sample_path := sample.get("path"), str):
        sample_ctx = TableContext(
            src_root=ctx.src_root,
            source=ctx.source,
            filename=ctx.filename,
            rel=sample_path,
            full_path=ctx.full_path,
        )
        size, rows = _copy_file(sample_ctx, dst_root, dropped, front)
        if dropped or front is not None:
            return _update_columns(sample, dropped, front, size, rows)
    return sample


def _copy_own_file(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
    source: str,
) -> tuple[frozenset[str], tuple[str, ...] | None, TableContext, int, int]:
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
    size, rows = _copy_file(ctx, dst_root, dropped, front)
    return dropped, front, ctx, size, rows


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
        dropped, front, ctx, own_size, rows = _copy_own_file(
            src_root, dst_root, node, source
        )
    else:
        dropped, front, ctx, own_size, rows = frozenset(), None, None, 0, 0
    copied: dict[str, Any] = {}
    for key, value in node.items():
        if key.startswith("deferred_"):
            continue
        if key == "sample_file" and isinstance(value, dict):
            if keep_own:
                copied[key] = _copy_sample(
                    ctx, dst_root, value, dropped, front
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
    return (
        (_update_columns(copied, dropped, front, own_size, rows), rows)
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
                    " ctag, DIVIDER_NORM, SRC columns, DIVIDER_RAW, and RAW"
                    " columns."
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
