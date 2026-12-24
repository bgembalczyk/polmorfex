"""Functions of the ``parsed_sources`` stage."""

import json
import time
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import (
    atomic_stage,
    escape,
    load_yaml,
    prepare_output_dir,
    sample_path_of,
    thinning_hash,
    write_summary_yaml,
)
from polmorfex.core.io.sampled_line_writer import LineSampler
from polmorfex.core.morphology import canonical_word
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    PARSED_SOURCES_DIRNAME,
    SUMMARY_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    public_source_ids,
    require_supported,
    select_sources,
)
from polmorfex.pipeline.nested_columns import render_json
from polmorfex.pipeline.normalized_words import normalize_words
from polmorfex.pipeline.parsed_parquet import (
    ENTRY_COLUMNS,
    NESTED,
    PARQUET_FILENAME,
    PROVENANCE,
    parquet_batch_readers,
    parquet_readers,
    write_parquet,
)
from polmorfex.pipeline.parsed_sources.constants import COLUMNS
from polmorfex.pipeline.parsed_sources.dataclasses import (
    ParsedSourcesOptions,
    ParsedSourcesResult,
)
from polmorfex.pipeline.word_extraction import RawSource, extract_words
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator, Sequence

    from polmorfex.pipeline.types import BatchReader, Normalized
    from polmorfex.readers import Entry, EntryReader


def encode_field(name: str, value: object) -> str:
    """Encode one field of an entry as a cell of the sample."""
    if name == "token":
        return "1" if value else "0"
    if name in {"links", "inflection"}:
        return json.dumps(value, ensure_ascii=False) if value else ""
    if name in NESTED:
        return render_json(value)
    return escape(value if isinstance(value, str) else repr(value))


def encode(entry: Entry, source: str) -> tuple[str, ...]:
    """Encode ``entry`` and its ``source`` as a table row."""
    return (
        *(
            encode_field(name, value)
            for name, value in zip(ENTRY_COLUMNS, entry, strict=True)
        ),
        escape(canonical_word(entry.form)),
        escape(canonical_word(entry.lemma)),
        source,
    )


def sample_line(item: Normalized, source: str) -> str:
    """Render a public sample row with the original TSV escaping."""
    entry, origin = item
    values = (*encode(entry, source), *(origin[k] for k in PROVENANCE))
    return "\t".join(values) + "\n"


def sample_key(entry: Entry) -> str:
    """Return the word that decides whether a row is in the sample.

    Most rows are a word. Those that are not name the word they are
    about, or the affix, or else the identity of a node.
    """
    if entry.form:
        return entry.form
    affix_info = entry.affix_info
    if affix_info:
        return affix_info.name
    node = entry.node
    keys = (
        *(analysis.form for analysis in entry.analyses),
        *(relation.word for relation in entry.relations),
        *(link[0] for link in entry.links),
        *((node.id,) if node else ()),
    )
    return next(filter(None, keys), "")


def sample_rows(
    sampler: LineSampler, source: str, items: Iterator[Normalized]
) -> Iterator[Normalized]:
    """Collect a TSV sample as the records pass through to Parquet."""
    for item in items:
        form = escape(sample_key(item[0]))
        sampler.sample(
            sampled=in_canary_sample(form, SAMPLE_MODULUS),
            public_line=partial(sample_line, item, source),
            key_hash=partial(thinning_hash, form),
        )
        yield item


def keep_sample_columns(
    sampler: LineSampler, columns: Sequence[str], kept: Sequence[str]
) -> None:
    """Drop from the closed sample the columns the table dropped."""
    positions = [number for number, name in enumerate(columns) if name in kept]
    path = sampler.sample_path
    lines = path.read_text(encoding="utf-8").split("\n")
    projected = (
        "\t".join(cells[number] for number in positions)
        for cells in (line.split("\t") for line in lines[:-1])
    )
    path.write_text(
        "".join(f"{line}\n" for line in projected), encoding="utf-8"
    )
    sampler.sample_columns = list(kept)
    sampler.invalidate_sample_hash()


def export(
    output: Path,
    public: frozenset[str],
    item: tuple[str, RawSource],
    *,
    threaded: bool = False,
) -> tuple[str, dict[str, object]]:
    """Write the parsed table of one source and return its summary."""
    source, native = item
    path = output / source / PARQUET_FILENAME
    columns = (*COLUMNS, *PROVENANCE)
    path.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        scratch = stack.enter_context(TemporaryDirectory(dir=path.parent))
        sampler = LineSampler(
            stack,
            sample_path_of(path).with_suffix(".tsv"),
            columns,
            lambda line: thinning_hash(line.split("\t", 1)[0]),
        )
        sampler.write_header()
        items = normalize_words(source, extract_words(native, Path(scratch)))
        written = write_parquet(
            path,
            source,
            sample_rows(sampler, source, items) if source in public else items,
            threaded=threaded,
        )
    keep_sample_columns(sampler, columns, written.columns)
    return source, {
        "path": path.relative_to(output).as_posix(),
        "storage": "local",
        "rows": written.rows,
        "bytes": path.stat().st_size,
        "sha256": compute_sha256(path),
        "columns": list(written.columns),
        "sample_file": sampler.sample_summary(output),
    }


def _row_count(table: dict[str, object]) -> int:
    """Return the row count recorded in one exported table summary."""
    rows = table["rows"]
    if not isinstance(rows, int):
        msg = f"Table 'rows' is not an int: {rows!r}"
        raise TypeError(msg)
    return rows


@atomic_stage(ParsedSourcesOptions)
def parse_sources(
    options: ParsedSourcesOptions | None = None,
) -> ParsedSourcesResult:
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
    selected = set(available) if opts.source_ids is None else opts.source_ids
    require_supported(selected)
    if opts.source_ids is not None:
        select_sources(opts.sources_dir, opts.source_ids)
    if missing := selected - available.keys():
        msg = f"Missing Stage 00b sources: {', '.join(sorted(missing))}"
        raise ValueError(msg)
    inputs = [
        (source, RawSource(opts.source_words_dir, source, available[source]))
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
                threaded=workers >= 2 * processes,
            ),
            inputs,
            processes,
        )
    )
    counts = {
        source: _row_count(table) for source, table in sorted(tables.items())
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
    return ParsedSourcesResult(
        summary_path=summary_path,
        sources=len(tables),
        records=sum(counts.values()),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )


def parsed_table_paths(
    directory: Path, source_ids: Collection[str] | None
) -> list[tuple[str, Path]]:
    """Resolve Stage 00c Parquet paths listed in ``SUMMARY.yaml``."""
    summary_path = directory / SUMMARY_FILENAME
    summary = cast(
        "dict[str, Any]",
        load_yaml(summary_path.read_text(encoding="utf-8")),
    )
    paths: list[tuple[str, Path]] = []
    for source, table in summary["tables"].items():
        if source_ids is not None and source not in source_ids:
            continue
        path = directory / table.get("path", f"{source}/{PARQUET_FILENAME}")
        if path.suffix != ".parquet":
            msg = f"Expected a Parquet source table: {path}"
            raise ValueError(msg)
        paths.append((source, path))
    return paths


def parsed_word_inputs(
    directory: Path,
    workers: int,
    *,
    columns: Sequence[str] = ENTRY_COLUMNS,
    source_ids: Collection[str] | None = None,
) -> list[tuple[str, EntryReader]]:
    """Read selected columns of Stage 00c tables in ordered ranges."""
    inputs: list[tuple[str, EntryReader]] = []
    for source, path in parsed_table_paths(directory, source_ids):
        readers = parquet_readers(path, workers, columns)
        inputs.extend((source, reader) for reader in readers)
    return inputs


def parsed_word_batch_inputs(
    directory: Path,
    workers: int,
    *,
    columns: Sequence[str],
    source_ids: Collection[str] | None = None,
) -> list[tuple[str, BatchReader]]:
    """Read selected Stage 00c columns directly as Arrow batches."""
    inputs: list[tuple[str, BatchReader]] = []
    for source, path in parsed_table_paths(directory, source_ids):
        readers = parquet_batch_readers(path, workers, columns)
        inputs.extend((source, reader) for reader in readers)
    return inputs
