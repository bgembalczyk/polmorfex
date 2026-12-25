"""Class of the ``parsed_sources`` stage."""

import time
from dataclasses import dataclass
from functools import partial
from typing import Any, cast

from polmorfex.core.io import (
    atomic_stage,
    load_yaml,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import PARSED_SOURCES_DIRNAME, SUMMARY_FILENAME
from polmorfex.core.source_flags import (
    public_source_ids,
    require_supported,
    select_sources,
)
from polmorfex.pipeline.parsed_sources.dataclasses import ParsedSourcesOptions
from polmorfex.pipeline.parsed_sources.functions import export
from polmorfex.pipeline.source_table_result import SourceTableResult
from polmorfex.pipeline.word_extraction import RawSource


def _row_count(table: dict[str, object]) -> int:
    """Return the row count recorded in one exported table summary."""
    rows = table["rows"]
    if not isinstance(rows, int):
        msg = f"Table 'rows' is not an int: {rows!r}"
        raise TypeError(msg)
    return rows


@dataclass(frozen=True, slots=True)
class ParsedSources(SourceTableResult):
    """Summary of the parsed source exports."""

    @staticmethod
    @atomic_stage(ParsedSourcesOptions)
    def parse(
        options: ParsedSourcesOptions | None = None,
    ) -> ParsedSources:
        """Export the parsed entries from each configured source."""
        t0 = time.perf_counter()
        opts = options if options is not None else ParsedSourcesOptions()
        summary_path = prepare_output_dir(opts.output_dir)
        workers = worker_count(opts.workers)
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
        inputs = [
            (
                source,
                RawSource(opts.source_words_dir, source, available[source]),
            )
            for source in sorted(selected)
        ]
        public = public_source_ids(opts.sources_dir)
        processes = max(1, min(len(inputs), workers))
        tables = dict(
            parallel_map(
                partial(
                    export,
                    opts.output_dir,
                    public,
                ),
                inputs,
                processes,
            )
        )
        counts = {
            source: _row_count(table)
            for source, table in sorted(tables.items())
        }
        write_summary_yaml(
            summary_path,
            {
                "stage": PARSED_SOURCES_DIRNAME,
                "description": (
                    "Normalized source records before merging and filtering."
                ),
                "tables": dict(sorted(tables.items())),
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
