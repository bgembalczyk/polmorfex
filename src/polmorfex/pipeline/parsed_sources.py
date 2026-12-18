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
    SampledTsvWriter,
    prepare_output_dir,
    sample_path_of,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_SOURCES_DIR,
    PARSED_SOURCES_DIRNAME,
    SUMMARY_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids
from polmorfex.pipeline.normalized_words import normalize_words
from polmorfex.readers import (
    Entry,
    EntryReader,
    lines,
    split_byte_ranges,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

_COLUMNS = (*Entry._fields, "sources")
_PROVENANCE = ("source_file", "source_table", "source_row", "source_field")
_ESCAPE = re.compile(r'[\x00-\x1f"\\]')
_SAMPLE_MODULUS = 3000
_FILENAME = "entries.tsv"
_REQUIRES_REFRESH = frozenset({"ccpl", "plwordnet", "psychatog_mtg_slang"})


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


def _escape(value: str) -> str:
    return (
        json.dumps(value, ensure_ascii=False)[1:-1]
        if _ESCAPE.search(value)
        else value
    )


def _unescape(value: str) -> str:
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def _encode(entry: Entry, source: str) -> tuple[str, ...]:
    return (
        *map(_escape, entry[:7]),
        "1" if entry.token else "0",
        _escape(entry.formation),
        _escape(entry.origin),
        json.dumps(entry.links, ensure_ascii=False) if entry.links else "",
        json.dumps(entry.inflection, ensure_ascii=False)
        if entry.inflection
        else "",
        _escape(entry.base_pos),
        source,
    )


def _decode(line: str) -> Entry:
    parts = line.split("\t")
    if len(parts) not in {len(_COLUMNS), len(_COLUMNS) + len(_PROVENANCE)}:
        msg = "Malformed parsed source record"
        raise ValueError(msg)
    form, lemma, pos, names, qual, seg, affix = map(_unescape, parts[:7])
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
        _unescape(parts[8]),
        _unescape(parts[9]),
        links,
        inflection,
        _unescape(parts[12]),
    )


def _export(
    output: Path,
    public: frozenset[str],
    item: tuple[str, Path],
) -> tuple[str, dict[str, object]]:
    source, native_path = item
    path = output / source / _FILENAME
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (path, sample_path_of(path)),
            (*_COLUMNS, *_PROVENANCE),
            public_sources=0,
        )
        for entry, row in normalize_words(source, native_path):
            values = (
                *_encode(entry, source),
                *(row[key] for key in _PROVENANCE),
            )
            table.write_public(
                values,
                list(values) if source in public else None,
                sampled=in_canary_sample(str(table.rows), _SAMPLE_MODULUS),
            )
    return source, table.summary(output)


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
    if missing := selected - available.keys():
        msg = f"Missing Stage 00b sources: {', '.join(sorted(missing))}"
        raise ValueError(msg)
    for source in sorted(selected & _REQUIRES_REFRESH):
        if not available[source].get("normalization_version"):
            msg = f"Rebuild Stage 00b for {source}: native schema is outdated"
            raise ValueError(msg)
    inputs = [
        (source, opts.source_words_dir / available[source]["path"])
        for source in sorted(selected)
    ]
    public = public_source_ids(opts.sources_dir)
    tables = dict(
        parallel_map(
            partial(_export, opts.output_dir, public),
            inputs,
            workers,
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


def _read(path: Path, span: tuple[int, int]) -> Iterator[Entry]:
    for line in lines(path, span):
        yield _decode(line)


def parsed_word_inputs(
    directory: Path, workers: int
) -> list[tuple[str, EntryReader]]:
    """Read Stage 00c exports in independent, line-aligned ranges."""
    summary_path = directory / SUMMARY_FILENAME
    summary = yaml.safe_load(summary_path.read_text(encoding="utf-8"))
    inputs: list[tuple[str, EntryReader]] = []
    for source in summary["tables"]:
        path = directory / source / _FILENAME
        with path.open("rb") as handle:
            header = split_tsv_line(handle.readline().decode("utf-8"))
            if header not in (list(_COLUMNS), [*_COLUMNS, *_PROVENANCE]):
                msg = f"Unexpected columns in {path}"
                raise ValueError(msg)
            offset = handle.tell()
        inputs.extend(
            (source, partial(_read, path, span))
            for span in split_byte_ranges(path, offset, max(1, workers // 2))
        )
    return inputs
