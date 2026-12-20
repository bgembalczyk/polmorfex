"""Export entry points of the ``source_words`` stage."""

import time
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import yaml

from polmorfex.core.io import atomic_stage, write_summary_yaml
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import SOURCE_WORDS_DIRNAME, SUMMARY_FILENAME
from polmorfex.core.source_flags import public_source_ids, require_supported
from polmorfex.pipeline.source_words.dataclasses import (
    RawSource,
    SourceWordsOptions,
    SourceWordsResult,
)
from polmorfex.pipeline.source_words.registry import SOURCE_READERS
from polmorfex.pipeline.source_words.word_table import WordTable


def export_source(
    root: Path, public: frozenset[str], raw: RawSource
) -> tuple[str, dict[str, object], int]:
    """Export the words of one source and return its summary."""
    directory = root / raw.source
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as tmp:
        with ExitStack() as stack:
            out = WordTable(
                stack, Path(tmp), raw.source, public=raw.source in public
            )
            SOURCE_READERS[raw.source](raw, out)
        table = out.table
        assert table is not None  # noqa: S101
        table.path = table.path.replace(directory / "words.tsv")
        table.sample_path = table.sample_path.replace(
            directory / "sample_words.tsv"
        )
        return raw.source, table.summary(root), table.rows


@atomic_stage(SourceWordsOptions, preserve=lambda opts: bool(opts.sources))
def export_source_words(
    options: SourceWordsOptions | None = None,
) -> SourceWordsResult:
    """Create word tables using only the completed Stage 00a exports."""
    t0 = time.perf_counter()
    opts = options if options is not None else SourceWordsOptions()
    raw_summary = yaml.safe_load(
        (opts.raw_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
    )
    selected = tuple(dict.fromkeys(opts.sources)) or tuple(
        sorted(raw_summary["tables"])
    )
    require_supported(selected)
    missing = set(selected) - SOURCE_READERS.keys()
    if missing:
        msg = f"Stage 00b readers missing: {', '.join(sorted(missing))}"
        raise ValueError(msg)
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = opts.output_dir / SUMMARY_FILENAME
    summary: dict[str, Any] = (
        yaml.safe_load(summary_path.read_text(encoding="utf-8"))
        if summary_path.is_file()
        else {
            "stage": SOURCE_WORDS_DIRNAME,
            "description": "Native word-level records from Stage 00a.",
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
    for source, table, count in parallel_map(
        partial(export_source, opts.output_dir, public),
        inputs,
        min(len(inputs), worker_count(opts.workers)),
    ):
        table["normalization_version"] = 1
        summary["tables"][source] = table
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
