"""Native table writer of the ``raw_sources`` stage."""

from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import sample_path_of
from polmorfex.core.io.sampled_jsonl_writer import (
    SampledJsonlWriter,
    json_text,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.sample_words import (
    in_sample,
    record_words,
    sample_key,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from contextlib import ExitStack
    from pathlib import Path


class Tables:
    """Write native tables and their licensed samples for one input."""

    def __init__(
        self, stack: ExitStack, directory: Path, source: str, *, public: bool
    ) -> None:
        """Set up the lazily opened tables of one source."""
        self.stack = stack
        self.directory = directory
        self.source = source
        self.public = public
        self.split = ""
        self.tables: dict[str, SampledJsonlWriter] = {}

    def jsonl(
        self,
        name: str,
        columns: Sequence[str],
        json_columns: Sequence[str] = (),
    ) -> SampledJsonlWriter:
        """Return the JSONL table, opening it on first use."""
        if name not in self.tables:
            path = self.directory / f"{name}.jsonl"
            self.tables[name] = SampledJsonlWriter(
                self.stack,
                (path, sample_path_of(path)),
                (*columns, "dataset"),
                json_columns,
            )
        return self.tables[name]

    def record(
        self, table: SampledJsonlWriter, record: dict[str, object]
    ) -> None:
        """Write a native record tagged with the source."""
        words = record_words(self.source, record)
        key = sample_key(words, record.get("id") or json_text(record))
        table.write(
            {**record, "dataset": self.source},
            public=self.public,
            sampled=in_sample(words)
            if words
            else in_canary_sample(key, SAMPLE_MODULUS),
            key=key,
        )

    def row(self, table: SampledJsonlWriter, cells: Sequence[object]) -> None:
        """Write named fields of a native JSONL record."""
        self.record(table, dict(zip(table.columns[:-1], cells, strict=True)))
