"""Export each source's parsed records before merging or filtering."""

import json
import re
import time
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

import yaml

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import (
    atomic_stage,
    prepare_output_dir,
    sample_path_of,
    thinning_hash,
    write_summary_yaml,
)
from polmorfex.core.io.sampled_line_writer import LineSampler
from polmorfex.core.morphology import canonical_word
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_SOURCES_DIR,
    PARSED_SOURCES_DIRNAME,
    SUMMARY_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    public_source_ids,
    require_supported,
    select_sources,
)
from polmorfex.pipeline.normalized_words import normalize_words
from polmorfex.pipeline.parsed_parquet import (
    KEY_COLUMNS,
    PARQUET_FILENAME,
    PROVENANCE,
    parquet_readers,
    write_parquet,
)
from polmorfex.readers import (
    Entry,
    EntryReader,
    lines,
    split_byte_ranges,
)
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.normalized_words import Normalized

COLUMNS = (*Entry._fields, *KEY_COLUMNS, "sources")
ESCAPE = re.compile(r'[\x00-\x1f"\\]')
SAMPLE_MODULUS = 300
TSV_FILENAME = "entries.tsv"
REQUIRES_REFRESH = frozenset({"ccpl", "plwordnet", "psychatog_mtg_slang"})


@dataclass(frozen=True, slots=True)
class ParsedSourcesOptions:
    """Paths and concurrency for Stage 00c."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    source_words_dir: Path = DEFAULT_SOURCE_WORDS_DIR
    output_dir: Path = DEFAULT_PARSED_SOURCES_DIR
    workers: int | None = None
    source_ids: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class ParsedSourcesResult:
    """Summary of the parsed source exports."""

    summary_path: Path
    sources: int
    records: int
    elapsed_seconds: float


def escape(value: str) -> str:
    """Escape ``value`` for a tab-separated cell."""
    return (
        json.dumps(value, ensure_ascii=False)[1:-1]
        if ESCAPE.search(value)
        else value
    )


def unescape(value: str) -> str:
    """Undo the escaping done by ``escape``."""
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def encode(entry: Entry, source: str) -> tuple[str, ...]:
    """Encode ``entry`` and its ``source`` as a table row."""
    return (
        *map(escape, entry[:7]),
        "1" if entry.token else "0",
        escape(entry.formation),
        escape(entry.origin),
        json.dumps(entry.links, ensure_ascii=False) if entry.links else "",
        json.dumps(entry.inflection, ensure_ascii=False)
        if entry.inflection
        else "",
        escape(entry.base_pos),
        escape(entry.homonym),
        escape(canonical_word(entry.form)),
        escape(canonical_word(entry.lemma)),
        source,
    )


def decode(line: str) -> Entry:
    """Decode a line of a parsed table into an entry."""
    parts = line.split("\t")
    if len(parts) not in {len(COLUMNS), len(COLUMNS) + len(PROVENANCE)}:
        msg = "Malformed parsed source record"
        raise ValueError(msg)
    form, lemma, pos, names, qual, seg, affix = map(unescape, parts[:7])
    links = (
        tuple(tuple(link) for link in json.loads(parts[10]))
        if parts[10]
        else ()
    )
    inflection = None
    if parts[11]:
        lemmas, meta, tag = json.loads(parts[11])
        inflection = (tuple(lemmas), meta, tag)
    return Entry(
        form,
        lemma,
        pos,
        names,
        qual,
        seg,
        affix,
        parts[7] == "1",
        unescape(parts[8]),
        unescape(parts[9]),
        links,
        inflection,
        unescape(parts[12]),
        unescape(parts[13]),
    )


def sample_line(item: Normalized, source: str) -> str:
    """Render a public sample row with the original TSV escaping."""
    entry, origin = item
    values = (*encode(entry, source), *(origin[k] for k in PROVENANCE))
    return "\t".join(values) + "\n"


def sample_rows(
    sampler: LineSampler, source: str, items: Iterator[Normalized]
) -> Iterator[Normalized]:
    """Collect a TSV sample as the records pass through to Parquet."""
    for item in items:
        form = escape(item[0].form)
        sampler.sample(
            sampled=in_canary_sample(form, SAMPLE_MODULUS),
            public_line=partial(sample_line, item, source),
            key_hash=partial(thinning_hash, form),
        )
        yield item


def export(
    output: Path,
    public: frozenset[str],
    item: tuple[str, Path],
    *,
    threaded: bool = False,
) -> tuple[str, dict[str, object]]:
    """Write the parsed table of one source and return its summary."""
    source, native_path = item
    path = output / source / PARQUET_FILENAME
    columns = (*COLUMNS, *PROVENANCE)
    with ExitStack() as stack:
        sampler = LineSampler(
            stack,
            sample_path_of(path).with_suffix(".tsv"),
            columns,
            lambda line: thinning_hash(line.split("\t", 1)[0]),
        )
        sampler.write_header()
        items = normalize_words(source, native_path)
        rows = write_parquet(
            path,
            source,
            sample_rows(sampler, source, items) if source in public else items,
            threaded=threaded,
        )
    return source, {
        "path": path.relative_to(output).as_posix(),
        "storage": "local",
        "rows": rows,
        "bytes": path.stat().st_size,
        "sha256": compute_sha256(path),
        "columns": list(columns),
        "sample_file": sampler.sample_summary(output),
    }


@atomic_stage(ParsedSourcesOptions)
def parse_sources(
    options: ParsedSourcesOptions | None = None,
) -> ParsedSourcesResult:
    """Export the parsed entries from each configured source."""
    t0 = time.perf_counter()
    opts = options if options is not None else ParsedSourcesOptions()
    summary_path = prepare_output_dir(opts.output_dir)
    workers = worker_count(opts.workers)
    summary = yaml.safe_load(
        (opts.source_words_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
    )
    available = summary["tables"]
    selected = set(available) if opts.source_ids is None else opts.source_ids
    require_supported(selected)
    if opts.source_ids is not None:
        select_sources(opts.sources_dir, opts.source_ids)
    if missing := selected - available.keys():
        msg = f"Missing Stage 00b sources: {', '.join(sorted(missing))}"
        raise ValueError(msg)
    for source in sorted(selected & REQUIRES_REFRESH):
        if not available[source].get("normalization_version"):
            msg = f"Rebuild Stage 00b for {source}: native schema is outdated"
            raise ValueError(msg)
    inputs = [
        (source, opts.source_words_dir / available[source]["path"])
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
        source: int(str(table["rows"]))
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
    return ParsedSourcesResult(
        summary_path,
        len(tables),
        sum(counts.values()),
        round(time.perf_counter() - t0, 2),
    )


def read(path: Path, span: tuple[int, int]) -> Iterator[Entry]:
    """Yield the entries of one line range of a parsed table."""
    for line in lines(path, span):
        yield decode(line)


def tsv_readers(path: Path, workers: int) -> list[EntryReader]:
    """Read previous Stage 00c artifacts in line-aligned ranges."""
    with path.open("rb") as handle:
        header = split_tsv_line(handle.readline().decode("utf-8"))
        if header not in (list(COLUMNS), [*COLUMNS, *PROVENANCE]):
            msg = f"Unexpected columns in {path}"
            raise ValueError(msg)
        offset = handle.tell()
    return [
        partial(read, path, span)
        for span in split_byte_ranges(path, offset, max(1, workers // 2))
    ]


def parsed_word_inputs(
    directory: Path,
    workers: int,
    *,
    columns: Sequence[str] = Entry._fields,
    source_ids: Collection[str] | None = None,
) -> list[tuple[str, EntryReader]]:
    """Read selected columns of Stage 00c tables in ordered ranges."""
    summary_path = directory / SUMMARY_FILENAME
    summary = yaml.safe_load(summary_path.read_text(encoding="utf-8"))
    inputs: list[tuple[str, EntryReader]] = []
    for source, table in summary["tables"].items():
        if source_ids is not None and source not in source_ids:
            continue
        path = directory / table.get("path", f"{source}/{TSV_FILENAME}")
        readers = (
            tsv_readers(path, workers)
            if path.suffix == ".tsv"
            else parquet_readers(path, workers, columns)
        )
        inputs.extend((source, reader) for reader in readers)
    return inputs
