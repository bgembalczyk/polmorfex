"""Class of the ``parsed_sources`` stage."""

import shutil
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import (
    atomic_stage,
    load_yaml,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.paths import PARSED_SOURCES_DIRNAME, SUMMARY_FILENAME
from polmorfex.core.source_flags import (
    require_supported,
    select_sources,
)
from polmorfex.pipeline.parsed_sources.constants import COPIED_SOURCES
from polmorfex.pipeline.parsed_sources.dataclasses import ParsedSourcesOptions
from polmorfex.pipeline.source_table_result import SourceTableResult

if TYPE_CHECKING:
    from pathlib import Path


def _copy_file(src_root: Path, dst_root: Path, rel: str) -> None:
    """Copy one relative file while preserving metadata."""
    target = dst_root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_root / rel, target)


def _copy_node(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Copy non-deferred Stage 00b files referenced by ``node``."""
    copied: dict[str, Any] = {}
    rows = 0
    if isinstance(path := node.get("path"), str):
        _copy_file(src_root, dst_root, path)
        rows += int(node.get("rows", 0))
    for key, value in node.items():
        if key == "deferred_file":
            continue
        if key == "sample_file" and isinstance(value, dict):
            if isinstance(sample_path := value.get("path"), str):
                _copy_file(src_root, dst_root, sample_path)
            copied[key] = value
        elif isinstance(value, dict):
            child, child_rows = _copy_node(src_root, dst_root, value)
            copied[key] = child
            rows += child_rows
        else:
            copied[key] = value
    return copied, rows


@dataclass(frozen=True, slots=True)
class ParsedSources(SourceTableResult):
    """Summary of the parsed source exports."""

    @staticmethod
    @atomic_stage(ParsedSourcesOptions)
    def parse(
        options: ParsedSourcesOptions | None = None,
    ) -> ParsedSources:
        """Copy selected Stage 00b tables verbatim into Stage 00c."""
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
        require_supported(selected)
        if opts.source_ids is not None:
            select_sources(opts.sources_dir, opts.source_ids)
        if missing := selected - available.keys():
            msg = f"Missing Stage 00b sources: {', '.join(sorted(missing))}"
            raise ValueError(msg)
        tables: dict[str, dict[str, Any]] = {}
        counts: dict[str, int] = {}
        for source in sorted(selected & COPIED_SOURCES):
            copied, rows = _copy_node(
                opts.source_words_dir, opts.output_dir, available[source]
            )
            tables[source] = copied
            counts[source] = rows
        write_summary_yaml(
            summary_path,
            {
                "stage": PARSED_SOURCES_DIRNAME,
                "description": (
                    "Exact copy of Stage 00b tables for sources awaiting"
                    " normalization."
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
