"""Functions of the ``parsed_sources`` stage."""

from contextlib import ExitStack
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import escape, sample_path_of, thinning_hash
from polmorfex.core.io.sampled_line_writer import LineSampler
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words import Normalized
from polmorfex.pipeline.parsed_parquet import (
    PARQUET_FILENAME,
    PROVENANCE,
    write_parquet,
)
from polmorfex.pipeline.parsed_sources.constants import COLUMNS
from polmorfex.pipeline.word_extraction import RawSource, extract_words

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence


def sample_rows(
    sampler: LineSampler, source: str, items: Iterator[Normalized]
) -> Iterator[Normalized]:
    """Collect a TSV sample as the records pass through to Parquet."""
    for item in items:
        form = escape(item.entry.sample_key())
        sampler.sample(
            sampled=in_canary_sample(form, SAMPLE_MODULUS),
            public_line=partial(item.sample_line, source),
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
