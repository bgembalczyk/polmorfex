"""Class of the ``raw_sources`` stage."""

import time
from collections import Counter
from dataclasses import dataclass
from functools import partial

from polmorfex.core.io import (
    atomic_stage,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import RAW_SOURCES_DIRNAME
from polmorfex.core.source_flags import public_source_ids, select_sources
from polmorfex.pipeline.raw_sources.constants import SPLIT_SOURCES
from polmorfex.pipeline.raw_sources.dataclasses import (
    Input,
    RawSourcesOptions,
)
from polmorfex.pipeline.raw_sources.exported_job import ExportedJob
from polmorfex.pipeline.source_table_result import SourceTableResult
from polmorfex.sources import is_reference_file, resolve_file_path


@dataclass(frozen=True, slots=True)
class RawSources(SourceTableResult):
    """Summary of the source-native exports."""

    @staticmethod
    @atomic_stage(RawSourcesOptions)
    def export(
        options: RawSourcesOptions | None = None,
    ) -> RawSources:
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
            for source, number in Counter(
                job[0].source for job in jobs
            ).items()
            if number == 1
        )
        counts: Counter[str] = Counter()
        tables: dict[str, dict[str, dict[str, dict[str, object]]]] = {}
        input_files: dict[str, dict[str, dict[str, object]]] = {}
        for exported in parallel_map(
            partial(
                ExportedJob.export,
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
                "description": (
                    "Source-native JSONL records before normalization."
                ),
                "tables": tables,
                "input_files": input_files,
                "stats": {
                    "per_source": dict(sorted(counts.items())),
                    "total_records": counts.total(),
                },
            },
            public_keys=("stats",),
        )
        return RawSources(
            summary_path=summary_path,
            sources=len(tables),
            records=counts.total(),
            elapsed_seconds=round(time.perf_counter() - t0, 2),
        )
