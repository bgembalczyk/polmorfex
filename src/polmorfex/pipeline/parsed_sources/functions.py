"""Functions of the ``parsed_sources`` stage."""

import json
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import escape, sample_path_of, thinning_hash
from polmorfex.core.io.sampled_line_writer import LineSampler
from polmorfex.core.morphology import canonical_word
from polmorfex.core.nested_values import render_json
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words import Normalized
from polmorfex.pipeline.parsed_parquet import (
    ENTRY_COLUMNS,
    PARQUET_FILENAME,
    PROVENANCE,
    write_parquet,
)
from polmorfex.pipeline.parsed_sources.constants import COLUMNS
from polmorfex.pipeline.word_extraction import RawSource, extract_words
from polmorfex.readers.base.entry import NESTED

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from polmorfex.readers import Entry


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
        form = escape(sample_key(item.entry))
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


def export(
    output: Path,
    public: frozenset[str],
    item: tuple[str, RawSource],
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
        items = Normalized.normalize_words(
            source, Row.read(extract_words(native, Path(scratch)))
        )
        written = write_parquet(
            path,
            source,
            sample_rows(sampler, source, items) if source in public else items,
        )
    keep_sample_columns(sampler, columns, written.columns)
    return source, {
        "path": path.relative_to(output).as_posix(),
        "storage": "local",
        "rows": written.rows,
        "bytes": path.stat().st_size,
        "columns": list(written.columns),
        "sample_file": sampler.sample_summary(output),
    }
