"""Class of the ``source_words`` stage."""

import time
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import atomic_stage, load_yaml, write_summary_yaml
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import SOURCE_WORDS_DIRNAME, SUMMARY_FILENAME
from polmorfex.core.source_flags import public_source_ids, require_supported
from polmorfex.pipeline.source_table_result import SourceTableResult
from polmorfex.pipeline.source_words.dataclasses import SourceWordsOptions
from polmorfex.pipeline.source_words.raw_source import RawSource

if TYPE_CHECKING:
    from collections.abc import Iterable


@dataclass(frozen=True, slots=True)
class SourceWords(SourceTableResult):
    """Summary of the exported tables."""

    deferred: int = 0

    @staticmethod
    @atomic_stage(SourceWordsOptions, preserve=lambda opts: bool(opts.sources))
    def export(
        options: SourceWordsOptions | None = None,
    ) -> SourceWords:
        """Copy the completed Stage 00a tables.

        Write them as tab-separated tables.
        """
        t0 = time.perf_counter()
        opts = options if options is not None else SourceWordsOptions()
        raw_summary = cast(
            "dict[str, Any]",
            load_yaml(
                (opts.raw_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
            ),
        )
        table_names: Iterable[str] = raw_summary["tables"]
        selected = tuple(dict.fromkeys(opts.sources)) or tuple(
            sorted(table_names)
        )
        require_supported(selected)
        opts.output_dir.mkdir(parents=True, exist_ok=True)
        summary_path = opts.output_dir / SUMMARY_FILENAME
        summary: dict[str, Any] = (
            cast(
                "dict[str, Any]",
                load_yaml(summary_path.read_text(encoding="utf-8")),
            )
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
            partial(
                RawSource.export_source,
                root=opts.output_dir,
                public=public,
            ),
            inputs,
            min(len(inputs), worker_count(opts.workers)),
        ):
            summary["tables"][source] = tables
            summary["stats"]["per_source"][source] = count
            if deferred_count:
                summary["stats"]["deferred_per_source"][source] = (
                    deferred_count
                )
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
        return SourceWords(
            summary_path=summary_path,
            sources=len(selected),
            records=sum(
                summary["stats"]["per_source"][source] for source in selected
            ),
            elapsed_seconds=round(time.perf_counter() - t0, 2),
            deferred=sum(
                summary["stats"]["deferred_per_source"].get(source, 0)
                for source in selected
            ),
        )
