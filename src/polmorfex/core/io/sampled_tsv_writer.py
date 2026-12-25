"""The ``SampledTsvWriter`` class."""

from typing import TYPE_CHECKING, Self, override

from polmorfex.core.io.functions import thinning_hash
from polmorfex.core.io.sampled_line_writer import SampledLineWriter
from polmorfex.core.io.source_columns import SourceColumns

if TYPE_CHECKING:
    from collections.abc import Sequence
    from contextlib import ExitStack
    from pathlib import Path


class SampledTsvWriter(SampledLineWriter):
    """Stream a full TSV and the public rows selected for its sample.

    A sample never exceeds ``MAX_SAMPLE_ROWS`` rows or
    ``MAX_SAMPLE_BYTES`` bytes. When it grows past either, every second
    key is dropped, chosen by a hash of the leading ``key_columns``
    cells (all cells when 0), so the rows that stay do not depend on
    the order or on the other rows. A table over ``FULL_SAMPLE_LIMIT``
    rows whose sample is shorter than ``MIN_SAMPLE_ROWS`` is topped up
    with the rows of the smallest key hashes, as far as the byte limit
    allows.
    """

    def __init__(
        self,
        stack: ExitStack,
        paths: tuple[Path, Path],
        columns: Sequence[str],
    ) -> None:
        """Open both TSVs and set their columns."""
        self.key_columns = 1
        sources = SourceColumns.of(columns)
        sample_columns = list(columns)
        has_provenance = (
            bool(sources.csv_indices or sources.flags) or "dataset" in columns
        )
        if not has_provenance:
            sample_columns.append("sources")
        super().__init__(stack, paths, columns, sample_columns)
        self._write_full_line("\t".join(self.columns) + "\n")
        self.write_header()

    @classmethod
    def open(
        cls,
        stack: ExitStack,
        target: Path,
        columns: list[str],
    ) -> Self:
        """Open this writer for ``target`` and its sample."""
        return cls(
            stack,
            (target, target.with_name(f"sample_{target.name}")),
            columns,
        )

    def _key_hash(self, cells: Sequence[str]) -> int:
        count = self.key_columns or len(cells)
        return thinning_hash("\t".join(cells[:count]))

    @override
    def _line_hash(self, line: str) -> int:
        return self._key_hash(line.rstrip("\n").split("\t"))

    def write_public(
        self,
        values: tuple[str, ...],
        public: list[str] | None,
        *,
        sampled: bool,
        key: str | None = None,
    ) -> None:
        """Write a row whose sample form the caller already filtered.

        ``key`` is the word that orders the sample when it is cut; by
        default the leading ``key_columns`` of the row.
        """
        self._emit_line(
            "\t".join(values) + "\n",
            sampled=sampled,
            public_line=lambda: (
                "\t".join(public) + "\n" if public is not None else None
            ),
            key_hash=lambda: (
                self._key_hash(values) if key is None else thinning_hash(key)
            ),
        )
