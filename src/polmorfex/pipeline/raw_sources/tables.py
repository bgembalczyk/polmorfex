"""Native table writer of the ``raw_sources`` stage."""

from typing import TYPE_CHECKING

from polmorfex.core.io import sample_path_of
from polmorfex.core.io.sampled_jsonl_writer import SampledJsonlWriter
from polmorfex.pipeline.raw_sources.constants import SAMPLE_MODULUS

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
        table.write(
            {**record, "dataset": self.source},
            public=self.public,
            modulus=SAMPLE_MODULUS,
        )

    def row(self, table: SampledJsonlWriter, cells: Sequence[object]) -> None:
        """Write named fields of a native JSONL record."""
        self.record(table, dict(zip(table.columns[:-1], cells, strict=True)))
