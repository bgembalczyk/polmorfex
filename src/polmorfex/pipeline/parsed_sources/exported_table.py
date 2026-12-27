"""The exported parsed table of one source."""

from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, NamedTuple

from polmorfex.core.io import sample_path_of, thinning_hash
from polmorfex.core.io.sampled_line_writer import LineSampler
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words import Normalized
from polmorfex.pipeline.parsed_parquet import (
    PARQUET_FILENAME,
    PROVENANCE,
    Written,
)
from polmorfex.pipeline.parsed_sources.constants import COLUMNS

if TYPE_CHECKING:
    from polmorfex.pipeline.source_words.raw_source import RawSource


class ExportedTable(NamedTuple):
    """One source's parsed table and its entry in the stage summary."""

    source: str
    path: Path
    rows: int
    size: int
    columns: list[str]
    sample_file: dict[str, object] | None

    @classmethod
    def export(
        cls, output: Path, public: frozenset[str], native: RawSource
    ) -> ExportedTable:
        """Write the parsed table of one source and keep its summary."""
        source = native.source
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
                source, Row.read(native.extract_words(Path(scratch)))
            )
            written = Written.write_parquet(
                path,
                source,
                sampler.sample_items(
                    items,
                    word_of=lambda item: item.entry.sample_key(),
                    line_of=lambda item: item.sample_line(source),
                )
                if source in public
                else items,
            )
        sampler.keep_columns(written.columns)
        return cls(
            source=source,
            path=path.relative_to(output),
            rows=written.rows,
            size=path.stat().st_size,
            columns=list(written.columns),
            sample_file=sampler.sample_summary(output),
        )

    def summary(self) -> dict[str, object]:
        """Return this table's entry in the stage summary."""
        entry: dict[str, object] = {
            "path": self.path.as_posix(),
            "storage": "local",
            "rows": self.rows,
            "bytes": self.size,
            "columns": self.columns,
        }
        if self.sample_file is not None:
            entry["sample_file"] = self.sample_file
        return entry
