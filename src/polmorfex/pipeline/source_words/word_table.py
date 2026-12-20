"""Word-table writer of the ``source_words`` stage."""

from typing import TYPE_CHECKING

from polmorfex.core.io import SampledTsvWriter
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.source_words.constants import (
    BASE_COLUMNS,
    SAMPLE_MODULUS,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.dataclasses import Record


class WordTable:
    """Write one source-specific TSV and its licensed sample."""

    def __init__(
        self, stack: ExitStack, directory: Path, source: str, *, public: bool
    ) -> None:
        """Set up the lazily started word table of one source."""
        self.stack = stack
        self.directory = directory
        self.source = source
        self.public = public
        self.table: SampledTsvWriter | None = None

    def start(self, columns: Sequence[str]) -> None:
        """Open the table with the given native ``columns``."""
        names = (*BASE_COLUMNS, *columns, "dataset")
        if len(set(names)) != len(names):
            msg = f"Duplicate Stage 00b column in {self.source}: {names}"
            raise ValueError(msg)
        self.table = SampledTsvWriter(
            self.stack,
            (
                self.directory / "words.tsv",
                self.directory / "sample_words.tsv",
            ),
            names,
            public_sources=0,
        )

    def write(
        self, word: str, record: Record, field: str, values: Sequence[str]
    ) -> None:
        """Write a ``word`` of ``record`` with its field and values."""
        from polmorfex.pipeline.source_words.functions import (  # noqa: PLC0415
            escape,
        )

        assert self.table is not None  # noqa: S101
        cells = (
            escape(word),
            escape(record.file),
            record.table,
            str(record.number),
            field,
            *values,
            self.source,
        )
        if len(cells) != len(self.table.columns):
            msg = f"Incorrect Stage 00b row width for {self.source}: {field}"
            raise ValueError(msg)
        public = None
        if self.public:
            public = list(cells)
            if len(self.table.sample_columns) > len(cells):
                public.append(self.source)
        self.table.write_public(
            cells,
            public,
            sampled=in_canary_sample(cells[0], SAMPLE_MODULUS),
        )
